# Pruebas de una visita completa y de lo que puede hacer cada rol: python manage.py test
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from solicitudes.management.commands.datos_demo import CLAVE_DEMO, dia_habil
from solicitudes.models import Funcionario, Persona, ResgistroVisita, Solicitud, Visitante


# Carga los datos de la demo antes de cada prueba
@override_settings(MODO_DEMO=True)
class PruebaBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('datos_demo', verbosity=0)

    # Inicia sesión con una cuenta de prueba
    def entrar(self, rol):
        self.client.logout()
        self.assertTrue(self.client.login(username=f'{rol}@reserva.test', password=CLAVE_DEMO))

    def solicitud(self, correo, estado):
        return Solicitud.objects.filter(id_visitante__id_persona__email=correo, estado_solicitud=estado).first()


class RecorridoDeUnaVisita(PruebaBase):
    def test_solicitar_aprobar_ver_qr_y_entrar(self):
        funcionaria = Funcionario.objects.get(id_persona__email='funcionario@reserva.test')
        datos = {'funcionario': funcionaria.id, 'fecha': dia_habil(8).strftime('%y-%m-%d'),
                 'horario': 'De 08:00 a 09:00', 'motivo': 'consulta de notas'}

        self.entrar('visitante')
        self.client.post('/registroSolicitud/', datos)
        nueva = Solicitud.objects.get(motivo='CONSULTA DE NOTAS')
        self.assertEqual(nueva.estado_solicitud, 'pendiente')
        self.assertEqual(self.client.get(f'/codigo_qr/{nueva.id}').status_code, 404)  # Todavía no está aprobada

        self.entrar('funcionario')
        self.client.get(f'/aprobarSolicitud/{nueva.id}')

        self.entrar('visitante')
        qr = self.client.get(f'/codigo_qr/{nueva.id}')
        self.assertEqual((qr.status_code, qr['Content-Type']), (200, 'image/jpeg'))

        respuesta = self.client.post('/procesar_qr/', {'qr_code': nueva.codigo_qr}).json()
        self.assertTrue(respuesta['success'])
        self.assertTrue(ResgistroVisita.objects.filter(id_solicitud=nueva).exists())
        # El código no sirve dos veces
        self.assertFalse(self.client.post('/procesar_qr/', {'qr_code': nueva.codigo_qr}).json()['success'])

    def test_no_se_repite_un_turno_ocupado(self):
        ocupada = self.solicitud('visitante@reserva.test', 'aprobado')
        antes = Solicitud.objects.count()
        self.entrar('visitante')
        self.client.post('/registroSolicitud/', {
            'funcionario': ocupada.id_funcionario_id, 'fecha': ocupada.fecha_reservada.strftime('%y-%m-%d'),
            'horario': ocupada.horario, 'motivo': 'otra vez'})
        self.assertEqual(Solicitud.objects.count(), antes)

    def test_los_horarios_ocupados_no_se_ofrecen(self):
        ocupada = self.solicitud('visitante@reserva.test', 'aprobado')
        self.entrar('visitante')
        libres = self.client.post('/obtener_horarios_funcionario/', {
            'id_funcionario': ocupada.id_funcionario_id,
            'fecha': ocupada.fecha_reservada.strftime('%y-%m-%d')}).json()['horarios']
        self.assertEqual([h['inicio'] for h in libres], ['08:00', '14:00'])

    def test_el_funcionario_agenda_en_su_propia_agenda(self):
        otro = Funcionario.objects.get(id_persona__email='talento@reserva.test')
        self.entrar('funcionario')
        self.client.post('/registroAgendamiento/', {
            'funcionario': otro.id, 'visitante': Visitante.objects.first().id, 'motivo': 'entrevista',
            'fecha': dia_habil(9).strftime('%y-%m-%d'), 'horario': 'De 09:00 a 10:00'})
        creada = Solicitud.objects.get(motivo='ENTREVISTA')
        self.assertEqual(creada.id_funcionario.id_persona.email, 'funcionario@reserva.test')
        self.assertEqual(creada.estado_solicitud, 'aprobado')


# Cada persona ve solo lo que le toca
class Permisos(PruebaBase):
    def test_nadie_responde_la_solicitud_de_otro(self):
        ajena = Solicitud.objects.get(id_funcionario__id_persona__email='talento@reserva.test')
        for rol in ('visitante', 'funcionario', 'guardia'):
            self.entrar(rol)
            for accion in ('aprobarSolicitud', 'rechazarSolicitud'):
                self.assertIn(self.client.get(f'/{accion}/{ajena.id}').status_code, (302, 404))
        ajena.refresh_from_db()
        self.assertEqual(ajena.estado_solicitud, 'pendiente')

    def test_nadie_ve_el_perfil_ni_el_qr_de_otro(self):
        ajeno = self.solicitud('visitante@reserva.test', 'aprobado')
        self.client.login(username='andrea@reserva.test', password=CLAVE_DEMO)
        self.assertEqual(self.client.get('/verUsuario/visitante@reserva.test').status_code, 404)
        self.assertEqual(self.client.get(f'/codigo_qr/{ajeno.id}').status_code, 404)

    def test_el_historial_y_el_escaner_son_del_guardia(self):
        for pagina in ('/historial/', '/escaner/'):
            self.client.logout()
            self.assertEqual(self.client.get(pagina).status_code, 302)
            self.entrar('visitante')
            self.assertEqual(self.client.get(pagina).status_code, 302)
            self.entrar('guardia')
            self.assertEqual(self.client.get(pagina).status_code, 200)

    def test_las_cuentas_demo_no_cambian_de_clave(self):
        self.entrar('visitante')
        self.client.post('/editarContraseña/visitante@reserva.test', {'password': 'Otra-clave-2026'})
        self.client.post('/editarContraseña/admin@reserva.test', {'password': 'Otra-clave-2026'})
        for rol in ('visitante', 'admin'):
            self.entrar(rol)

    def test_el_administrador_demo_no_entra_al_panel_de_django(self):
        self.entrar('admin')
        self.assertEqual(self.client.get('/adminFuncionarios/').status_code, 200)
        self.assertEqual(self.client.get('/admin/').status_code, 302)


# Datos de prueba
class DatosDemo(PruebaBase):
    def test_solo_funciona_en_modo_demo(self):
        with override_settings(MODO_DEMO=False), self.assertRaises(CommandError):
            call_command('datos_demo')
        self.assertTrue(Solicitud.objects.exists())

    def test_registrarse_y_que_el_reinicio_borre_la_cuenta(self):
        cedula = self.client.get('/visitante/').context['cedula']
        self.client.post('/registroVisitante/', {
            'nombre': 'Rosa', 'apellido': 'Prueba', 'cedula': cedula, 'email': 'rosa@example.com',
            'celular': '0000000000', 'ciudad': 'Milagro', 'password': 'Clave-de-rosa-1'})
        self.assertTrue(self.client.login(username='rosa@example.com', password='Clave-de-rosa-1'))
        self.assertEqual(self.client.get('/solicitudes_visitante/').status_code, 200)

        call_command('datos_demo', verbosity=0)
        self.assertFalse(User.objects.filter(username='rosa@example.com').exists())
        self.assertFalse(Persona.objects.filter(email='rosa@example.com').exists())


# Si el correo falla, la visita queda aprobada igual
class Correos(PruebaBase):
    @patch.dict('os.environ', {'EMAIL': 'prueba@example.com', 'PASSWORD_EMAIL': 'x'})
    @patch('solicitudes.funciones.smtplib.SMTP', side_effect=OSError('puerto bloqueado'))
    def test_si_el_correo_falla_la_visita_queda_aprobada(self, smtp):
        pendiente = self.solicitud('pablo@reserva.test', 'pendiente')
        Persona.objects.filter(email='pablo@reserva.test').update(email='pablo@example.com')
        self.entrar('funcionario')
        self.assertEqual(self.client.get(f'/aprobarSolicitud/{pendiente.id}').status_code, 302)
        smtp.assert_called_once()
        pendiente.refresh_from_db()
        self.assertEqual(pendiente.estado_solicitud, 'aprobado')
