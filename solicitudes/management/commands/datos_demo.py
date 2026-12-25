"""Carga los datos inventados de la demo.

Uso: python manage.py datos_demo
Borra todo lo que haya en la base y lo vuelve a crear, por eso solo funciona con MODO_DEMO=True.
"""
from datetime import date, datetime, time, timedelta
import secrets

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from solicitudes.models import (
    Cargo, Funcionario, Horario, Persona, ResgistroVisita, Solicitud, TipoUsuario, Usuario, Visitante,
)

# Contraseña de todas las cuentas de prueba. Es pública a propósito: también está en el README
CLAVE_DEMO = 'Demo2026!'

# correo, nombres, apellidos, ciudad, cargo, horas de atención
FUNCIONARIOS = [
    ('funcionario@reserva.test', 'LUCÍA', 'ANDRADE VERA', 'MILAGRO', 'COORDINADORA ACADÉMICA', (8, 9, 10, 14)),
    ('talento@reserva.test', 'MARTÍN', 'ESPINOZA RUIZ', 'GUAYAQUIL', 'DIRECTOR DE TALENTO HUMANO', (9, 10, 11)),
    ('biblioteca@reserva.test', 'CARMEN', 'SALTOS PONCE', 'NARANJITO', 'JEFA DE BIBLIOTECA', (8, 14, 15)),
    ('guardia@reserva.test', 'JORGE', 'MACÍAS LEÓN', 'MILAGRO', 'GUARDIA', (8,)),
]

# correo, nombres, apellidos, ciudad
VISITANTES = [
    ('visitante@reserva.test', 'DANIEL', 'CEDEÑO MORA', 'MILAGRO'),
    ('andrea@reserva.test', 'ANDREA', 'VILLACÍS SOTO', 'DURÁN'),
    ('pablo@reserva.test', 'PABLO', 'ZAMBRANO REYES', 'YAGUACHI'),
]

# visitante, funcionario, motivo, días hábiles desde hoy (negativo = ya pasó), hora, estado
SOLICITUDES = [
    (0, 0, 'REVISIÓN DEL PLAN DE ESTUDIOS', 2, 9, 'aprobado'),
    (0, 1, 'ENTREGA DE DOCUMENTOS PARA PASANTÍAS', 3, 10, 'pendiente'),
    (0, 2, 'DONACIÓN DE LIBROS', -4, 14, 'procesado'),
    (1, 0, 'CONSULTA SOBRE CONVALIDACIÓN DE MATERIAS', 2, 10, 'pendiente'),
    (1, 0, 'REUNIÓN DE BIENVENIDA', -2, 8, 'procesado'),
    (2, 0, 'PROPUESTA DE CONVENIO', 5, 14, 'pendiente'),
    (2, 0, 'VENTA DE SUMINISTROS', -1, 9, 'rechazado'),
]


def dia_habil(dias):
    """Devuelve la fecha que está a esa cantidad de días hábiles de hoy."""
    fecha, paso = date.today(), 1 if dias > 0 else -1
    while dias:
        fecha += timedelta(days=paso)
        if fecha.weekday() < 5:  # De lunes a viernes
            dias -= paso
    return fecha


class Command(BaseCommand):
    help = 'Borra los datos y carga los de la demo (necesita MODO_DEMO=True)'

    @transaction.atomic  # Si algo falla, la base queda como estaba
    def handle(self, *args, **options):
        if not settings.MODO_DEMO:
            raise CommandError('Este comando borra todos los datos. Solo funciona con MODO_DEMO=True.')

        # 1. Borrar todo lo anterior, incluidas las cuentas que crearon quienes probaron la demo
        cuentas = [f[0] for f in FUNCIONARIOS] + [v[0] for v in VISITANTES] + ['admin@reserva.test']
        for modelo in (ResgistroVisita, Solicitud, Usuario, Funcionario, Visitante, Persona, Horario, Cargo, TipoUsuario):
            modelo.objects.all().delete()
        User.objects.exclude(username__in=cuentas).delete()

        # 2. Roles
        self.tipos = {}
        for nombre in ('FUNCIONARIO', 'GUARDIA', 'VISITANTE'):
            self.tipos[nombre] = TipoUsuario.objects.create(nombre=nombre)
            Group.objects.get_or_create(name=nombre)
        self.numero = 0

        # 3. Horarios de una hora
        horarios = {
            h: Horario.objects.create(HorarioInicio=time(h), HorarioFin=time(h + 1)) for h in (8, 9, 10, 11, 14, 15)
        }

        # 4. Funcionarios y guardia
        funcionarios = []
        for correo, nombres, apellidos, ciudad, cargo, horas in FUNCIONARIOS:
            rol = 'GUARDIA' if cargo == 'GUARDIA' else 'FUNCIONARIO'
            persona = self.crear_cuenta(correo, nombres, apellidos, ciudad, rol)
            funcionario = Funcionario.objects.create(id_persona=persona, id_cargo=Cargo.objects.create(nombre=cargo))
            funcionario.horario.set([horarios[h] for h in horas])
            funcionarios.append(funcionario)

        # 5. Visitantes
        visitantes = [
            Visitante.objects.create(id_persona=self.crear_cuenta(correo, nombres, apellidos, ciudad, 'VISITANTE'))
            for correo, nombres, apellidos, ciudad in VISITANTES
        ]

        # 6. Solicitudes en todos los estados, con fechas cercanas a hoy
        for visitante, funcionario, motivo, dias, hora, estado in SOLICITUDES:
            fecha = dia_habil(dias)
            solicitud = Solicitud.objects.create(
                id_visitante=visitantes[visitante],
                id_funcionario=funcionarios[funcionario],
                motivo=motivo,
                fecha=min(date.today(), fecha) - timedelta(days=2),
                fecha_reservada=fecha,
                horario=f'De {hora:02}:00 a {hora + 1:02}:00',
                codigo_qr=secrets.token_hex(16),
                estado_solicitud=estado,
                estado=estado in ('pendiente', 'aprobado'),
            )
            if estado == 'procesado':
                entrada = timezone.make_aware(datetime.combine(fecha, time(hora - 1, 52)))
                ResgistroVisita.objects.create(id_solicitud=solicitud, fecha_ingreso=entrada)

        # 7. Administrador: usa los paneles de la aplicación, pero no entra a /admin/ de Django
        self.crear_usuario('admin@reserva.test', 'ADMINISTRADOR', 'DEMO', es_admin=True)
        if options['verbosity']:
            self.stdout.write('Datos de la demo listos.')

    def crear_usuario(self, correo, nombres, apellidos, es_admin=False):
        """Crea la cuenta con la que se inicia sesión, o deja como nueva la que ya existía."""
        usuario, _ = User.objects.update_or_create(username=correo, defaults={
            'email': correo, 'first_name': nombres, 'last_name': apellidos,
            'is_active': True, 'is_staff': False, 'is_superuser': es_admin,
        })
        if not usuario.check_password(CLAVE_DEMO):
            usuario.set_password(CLAVE_DEMO)
            usuario.save()
        return usuario

    def crear_cuenta(self, correo, nombres, apellidos, ciudad, rol):
        """Crea la persona, su usuario y su rol."""
        self.numero += 1
        persona = Persona.objects.create(
            nombres=nombres, apellidos=apellidos, email=correo, ciudad=ciudad,
            cedula=f'99{self.numero:08}',      # No existe la provincia 99: no es la cédula de nadie
            telefono=f'00{self.numero:08}',    # Tampoco es un teléfono real
        )
        Usuario.objects.create(id_persona=persona, id_tipousuario=self.tipos[rol], username=correo)
        self.crear_usuario(correo, nombres, apellidos).groups.set([Group.objects.get(name=rol)])
        return persona
