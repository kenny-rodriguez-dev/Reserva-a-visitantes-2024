from django.db import models
from datetime import datetime
from django.templatetags.static import static
from django.utils import timezone


# Rol de la persona: funcionario, guardia o visitante
class TipoUsuario(models.Model):
    nombre = models.CharField('Nombre', max_length=50)
    estado = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'TipoUsuario'
        verbose_name_plural = 'TipoUsuarios'

    def __str__(self):
        return self.nombre


# Cargo que ocupa un funcionario
class Cargo(models.Model):
    nombre = models.CharField('Nombre', max_length=50)
    estado = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Cargo'
        verbose_name_plural = 'Cargos'

    def __str__(self):
        return self.nombre

# Datos personales que comparten funcionarios y visitantes
class Persona(models.Model):
    nombres = models.CharField('Nombres', max_length=60)
    apellidos = models.CharField('Apellidos', max_length=60)
    cedula = models.CharField('Cedula',max_length=10, unique=True)
    email = models.CharField('Correo',max_length=50, unique=True)
    telefono = models.CharField('Teefono',max_length=10)
    ciudad = models.CharField('Ciudad', max_length=20, blank=True)
    avatar = models.ImageField('Avatar',upload_to='avatar/persona/%Y/%m/%d/', default='avatar/default_avatar.png')

    class Meta:
        verbose_name = 'Persona'
        verbose_name_plural = 'Personas'
    def __str__(self):
       return f'{self.nombres} {self.apellidos}'

    @property
    def foto_url(self):
        # Foto de la persona, o un dibujo si no subió ninguna
        if self.avatar and self.avatar.storage.exists(self.avatar.name):
            return self.avatar.url
        return static('img/avatar.svg')


# Hora de inicio y de fin de un turno
class Horario(models.Model):
    HorarioInicio = models.TimeField(blank=True)
    HorarioFin = models.TimeField(blank=True)
    estado = models.BooleanField(default=True)

    def __str__(self):
        return f'{self.HorarioInicio} - {self.HorarioFin}'


# Persona que recibe las visitas
class Funcionario(models.Model):
    id_persona = models.ForeignKey(Persona, on_delete=models.CASCADE)
    id_cargo = models.ForeignKey(Cargo, on_delete=models.CASCADE)
    horario = models.ManyToManyField(Horario)
    estado = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Funcionario'
        verbose_name_plural = 'Funcionarios'

    def __str__(self):
        return self.id_persona.nombres
    


# Persona que pide una visita
class Visitante(models.Model):
    id_persona = models.ForeignKey(Persona, on_delete=models.CASCADE)
    estado = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Visitante'
        verbose_name_plural = 'Visitantes'

    def __str__(self):
        return f'{self.id_persona.nombres} {self.id_persona.apellidos}'
    


# Une a una persona con su rol y su cuenta
class Usuario(models.Model):
    id_persona = models.ForeignKey(Persona, on_delete=models.CASCADE)
    id_tipousuario = models.ForeignKey(TipoUsuario, on_delete=models.CASCADE)
    # La contraseña no va aquí: Django la guarda cifrada en su propia tabla de usuarios
    username = models.CharField('Usuario', max_length=50)
    estado = models.BooleanField(default=True)
    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'

    def __str__(self):
        return self.id_persona.nombres



# Visita que pide un visitante
class Solicitud(models.Model):
    ESTADO_CHOICES = [
        ('pendiente', 'Pendiente'),
        ('aprobado', 'Aprobado'),
        ('rechazado', 'Rechazado'),
        ('procesado', 'Procesado'),
    ]
    id_visitante = models.ForeignKey(Visitante, on_delete=models.CASCADE)
    id_funcionario = models.ForeignKey(Funcionario, on_delete=models.CASCADE)
    motivo = models.CharField('Motivo', max_length=50)
    fecha = models.DateField(default=datetime.now)
    fecha_reservada = models.DateField(null=True)
    horario = models.CharField( max_length=50)
    # Código que va dentro del QR
    codigo_qr = models.CharField('Codigo Qr',max_length=255, unique=True)
    estado_solicitud = models.CharField('Estado', max_length=20, choices=ESTADO_CHOICES, default='pendiente', blank=True)
    estado = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'Solicitud'
        verbose_name_plural = 'Solicitudes'

    def __str__(self):
        return f'{self.id_visitante.id_persona.nombres}-{self.id}'



# Entrada de un visitante al edificio
class ResgistroVisita(models.Model):
    id_solicitud = models.ForeignKey(Solicitud, on_delete=models.CASCADE)
    fecha_ingreso = models.DateTimeField('Fecha de ingreso', default=timezone.now)
    estado = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'ResgistroVisita'
        verbose_name_plural = 'ResgistroVisitas'

    def __str__(self):
        return self.id_solicitud.id_visitante.id_persona.nombres
