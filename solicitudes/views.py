from django.shortcuts import render, redirect
from .models import *
from django.contrib.auth.views import LoginView,LogoutView,TemplateView
from django.conf import settings as setting
from datetime import date, datetime
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.models import User,Group
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt, ensure_csrf_cookie
from django.views.decorators.http import require_POST

import re
import random
import secrets
from django.db.models import Count, Q

from django.template.loader import render_to_string
from django.contrib import messages

from solicitudes.funciones import generar_codigo_qr, enviarCorreo

# Permisos: qué roles pueden entrar a cada pantalla
def is_funcionario_or_superuser(user):
    return user.groups.filter(name='FUNCIONARIO').exists() or user.is_superuser

def is_funcionario_or_superuser_or_guardia(user):
    return user.groups.filter(name='FUNCIONARIO').exists() or user.groups.filter(name='GUARDIA').exists() or user.is_superuser

def is_visitante_or_superuser(user):
    return user.groups.filter(name='VISITANTE').exists() or user.is_superuser

def is_guardia_or_superuser(user):
    return user.groups.filter(name='GUARDIA').exists() or user.is_superuser

def is_superuser(user):
    return user.is_superuser

# Datos de la persona que inició sesión
def persona_de(user):
    usuario = Usuario.objects.filter(username=user.username).select_related('id_persona').first()
    return usuario.id_persona if usuario else None

# Las cuentas de prueba terminan en @reserva.test
def es_cuenta_demo(username):
    return username.endswith('@reserva.test')

# Cada persona ve solo su cuenta. El administrador puede ver todas
def solo_su_cuenta(request, username):
    if not (request.user.username == username or request.user.is_superuser):
        raise Http404

# Código al azar que va dentro del QR
def generar_codigo():
    return secrets.token_hex(16)

# Foto que subió la persona. En la demo no se guardan fotos
def foto_enviada(request):
    return None if setting.MODO_DEMO else request.FILES.get('avatar', None)

# Revisa que el turno esté libre. Devuelve el problema, o None si no hay ninguno
def revisar_turno(funcionario, fecha, horario):
    if fecha <= date.today():
        return 'elige una fecha a partir de mañana'
    turnos = [f'De {h.HorarioInicio:%H:%M} a {h.HorarioFin:%H:%M}' for h in funcionario.horario.all()]
    if horario not in turnos:
        return 'elige un horario disponible'
    if Solicitud.objects.filter(id_funcionario=funcionario, fecha_reservada=fecha, horario=horario, estado=True).exists():
        return 'ese horario ya está ocupado'
    return None

# Inicio de sesión
class LoginFormView(LoginView):
    template_name ='login.html'

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(setting.LOGIN_REDIRECT_URL)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs) :
        context=super().get_context_data(**kwargs)
        context['title']="Iniciar Secion"
        return context
    
# Pantalla de inicio con el calendario
class adminInicioView(TemplateView):
   
    template_name = 'inicio.html'

    def dispatch(self, request, *args, **kwargs):
        # El administrador no pide visitas, entra directo a la lista de funcionarios
        if request.user.is_superuser:
            return redirect('/adminFuncionarios/')
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        listaFuncionarios = Funcionario.objects.filter(estado=True ).order_by('id')
        listaVisitantes = Visitante.objects.all().order_by('id')
        listaUsuarios = Usuario.objects.all().order_by('id')
        context['listaFuncionarios'] = listaFuncionarios
        context['listaUsuarios'] = listaUsuarios
        context['listaVisitantes'] = listaVisitantes
        return context


# Perfil de la persona
def verUsuario(request, username):
    solo_su_cuenta(request, username)
    usuario = get_object_or_404(Usuario, username=username)
    return render(request, 'perfil.html', {'usuario': usuario})

# Pantalla para cambiar la contraseña
def contraUsuario(request, username):
    solo_su_cuenta(request, username)
    usuario = get_object_or_404(Usuario, username=username)
    return render(request, 'cambio_contra.html', {'usuario': usuario})

# Guarda la contraseña nueva
@require_POST
def editarContraseña(request, username):
    solo_su_cuenta(request, username)
    user = get_object_or_404(User, username=username)
    if setting.MODO_DEMO and es_cuenta_demo(username):
        # Si alguien la cambia, los demás ya no pueden entrar a la demo
        messages.warning(request, 'Esta es una cuenta de prueba: su contraseña no se puede cambiar.')
        return redirect(f'/contraUsuario/{username}')
    n_contrasena = request.POST.get('password', '')
    try:
        validate_password(n_contrasena, user)
    except ValidationError:
        messages.warning(request, 'Usa una contraseña más segura: mínimo 8 caracteres, con letras y números.')
        return redirect(f'/contraUsuario/{username}')
    user.set_password(n_contrasena)
    user.save()
    if request.user == user:
        update_session_auth_hash(request, user)  # Para que no se cierre la sesión
    messages.success(request, 'Contraseña actualizada correctamente!')
    return redirect('/')

# Lista de horarios
@user_passes_test(is_funcionario_or_superuser)
def adminHorario(request):
    listaHorarios = Horario.objects.all().order_by('id')
    return render(request, 'adminHorarios.html', {'horarios': listaHorarios})

# Guarda un horario nuevo
@user_passes_test(is_superuser)
def registroHorario(request):
    try:
        horaInicio = (datetime.strptime(request.POST['horaInicio'], "%I:%M %p")).strftime("%H:%M:%S")
        horaFin = (datetime.strptime(request.POST['horaFin'], "%I:%M %p")).strftime("%H:%M:%S")

        horario = Horario.objects.create(
            HorarioInicio = horaInicio,
            HorarioFin = horaFin
        )
        messages.success(request,'¡Horario registrado con exito!')  
    except:
        messages.warning(request,'¡Error inesperado: No se registro el horario')
    return redirect('/adminHorario')

# Pantalla para editar un horario
@user_passes_test(is_superuser)
def edicionHorario(request, id):
    horario = Horario.objects.get(id=id)
    return render(request, 'edicionHorario.html', {'horario': horario})

# Guarda los cambios del horario
@user_passes_test(is_superuser)
def editarHorario(request):
    id = request.POST['horarioId']
    n_horaInicio = (datetime.strptime(request.POST['horaInicio'], "%I:%M %p")).strftime("%H:%M:%S")
    n_horaFin = (datetime.strptime(request.POST['horaFin'], "%I:%M %p")).strftime("%H:%M:%S")
    
    horario = Horario.objects.get(id=id)
    try:
        if not(str(horario.HorarioInicio) == n_horaInicio and str(horario.HorarioFin) == n_horaFin):
            horario.HorarioInicio = n_horaInicio
            horario.HorarioFin = n_horaFin
            horario.estado = True
            horario.save()
    
        horario.estado = True
        horario.save()
        messages.success(request,'¡Horario actualizado!')  
    except:
        messages.warning(request,'¡Error inesperado: No se edito el horario')
    return redirect('/adminHorario')

# No lo borra, solo lo deja inactivo
@user_passes_test(is_superuser)
def eliminarHorario(request,id):
    horario = Horario.objects.get(id=id)
    horario.estado = False
    horario.save()
    messages.success(request,'¡Horario eliminado con exito!')  
    return redirect('/adminHorario')

# Crea los roles la primera vez
@user_passes_test(is_superuser)
def registroRoles(request):
    try:
        # Revisa si ya existen
        existencia_roles = TipoUsuario.objects.filter(Q(nombre='VISITANTE')) and Group.objects.filter(Q(name='VISITANTE')) and Cargo.objects.filter(Q(nombre='GUARDIA')) 
        if existencia_roles.exists():
            messages.warning(request, '¡Ya existen estos registros!')
            return redirect('/adminCargos')
        else:
            TipoUsuario.objects.create(
                    nombre='FUNCIONARIO')     
            Group.objects.create(
                    name='FUNCIONARIO')
            TipoUsuario.objects.create(
                    nombre='GUARDIA') 
            Group.objects.create(
                    name='GUARDIA')
            TipoUsuario.objects.create(
                    nombre='VISITANTE') 
            Group.objects.create(
                name='VISITANTE')
            Cargo.objects.create(
                nombre='GUARDIA'
            )
            messages.success(request,'¡Roles registrados correctamente!')
    except :
        messages.warning(request, '¡SE PRODUJO UN ERROR!')
    return redirect('/adminCargos')

# Lista de cargos
@user_passes_test(is_superuser)
def adminCargo(request):
    listaCargos = Cargo.objects.all().order_by('id')
    return render(request, 'adminCargos.html', {'cargos': listaCargos})

# Guarda un cargo nuevo
@user_passes_test(is_superuser)
def registroCargo(request):
    try:
        nombres = request.POST['nombres'].upper()
        if Cargo.objects.filter(nombre=nombres).exists():
                messages.warning(request,'¡No se registro: El cargo ya existe!')
        else:
            cargo = Cargo.objects.create(
                        nombre=nombres,
                    )     
            messages.success(request,'¡Nueva cargo registrado!')
    except:
        messages.warning(request,'¡Error inesperado: No se registro el cargo')
    return redirect('/adminCargos')

# Pantalla para editar un cargo
@user_passes_test(is_superuser)
def edicionCargo(request, id):
    cargo = Cargo.objects.get(id=id)
    return render(request, 'edicionCargo.html', {'cargo': cargo})

# Guarda los cambios del cargo
@user_passes_test(is_superuser)
def editarCargo(request):
    try:
        id = request.POST['funcionarioid']
        n_nombres = request.POST.get('nombres').upper()
        if Cargo.objects.filter(nombre=n_nombres).exclude(id=id).exists():
            messages.warning(request,'¡No se actualizo: El cargo ya existe!')
        else:
            cargo = Cargo.objects.get(id=id)  
            cargo.nombre = n_nombres
            cargo.estado = True
            cargo.save()
            messages.success(request,'¡Cargo actualizado!')
    except:
        messages.warning(request,'¡Error inesperado: No se edito el cargo')
    return redirect('/adminCargos')

# No lo borra, solo lo deja inactivo
@user_passes_test(is_superuser)
def eliminarCargo(request, id):
    cargo = Cargo.objects.get(id=id)
    cargo.estado=False
    cargo.save()
    messages.success(request,'¡Cargo eliminado con exito!')
    return redirect('/adminCargos')


# Revisa que la cédula sea válida, con el último número
def validar_cedula(cedula):
    if not cedula.isdigit() or len(cedula) != 10:
        return False
    provincia = int(cedula[:2])
    if provincia < 1 or provincia > 24:  # Son 24 provincias
        return False
    coeficientes = [2, 1, 2, 1, 2, 1, 2, 1, 2]
    total = 0
    for i, coeficiente in enumerate(coeficientes):
        valor = int(cedula[i]) * coeficiente
        total += valor if valor < 10 else valor - 9
    verificador_calculado = (total % 10) if (total % 10) == 0 else 10 - (total % 10)
    verificador = int(cedula[-1])
    return verificador_calculado == verificador

# Cédula inventada para la demo. Las personas no tienen un 9 en el tercer número
def cedula_inventada():
    base = '249' + ''.join(str(random.randint(0, 9)) for _ in range(6))
    return next(base + str(d) for d in range(10) if validar_cedula(base + str(d)))

# Pantalla de registro. En la demo ya trae una cédula inventada, para no pedir la real
def visitante(request):
    cedula = cedula_inventada() if setting.MODO_DEMO else ''
    return render(request, 'registro.html', {'cedula': cedula})

# Crea la cuenta del visitante. Si algo falla no se guarda nada
@require_POST
@transaction.atomic
def registroVisitante(request):
    nombres = request.POST['nombre'].upper()
    apellidos = request.POST['apellido'].upper()
    cedula = request.POST['cedula']
    correo = request.POST['email']
    telefono = request.POST['celular']
    ciudad = request.POST['ciudad'].upper()
    foto = foto_enviada(request)
    contrasena=request.POST['password']

    usuarios= correo
    if not foto:
        foto = Persona._meta.get_field('avatar').get_default()
    if not(validar_cedula(cedula)):
        messages.warning(request,'¡No se registro: Cedula invalidad!')
        return redirect('/visitante')
    elif Persona.objects.filter(cedula=cedula).exists():
        messages.warning(request,'¡No se registro: La cedula ya existe!')
        return redirect('/visitante')
    elif Persona.objects.filter(email=correo).exists() or User.objects.filter(username=correo).exists():
        messages.warning(request,'¡No se registro: El email ya existe!')
        return redirect('/visitante')
    else:
        persona = Persona.objects.create(
                nombres=nombres,
                apellidos=apellidos,
                cedula=cedula,
                email=correo,
                telefono=telefono,
                ciudad = ciudad,
                avatar = foto,
            )
        # Lo guarda como visitante
        visitantes = Visitante.objects.create(
            id_persona=persona,
        )
        tipo_user=TipoUsuario.objects.get(nombre='VISITANTE')
        # Le pone el rol
        user=Usuario.objects.create(
            id_persona=persona,
            id_tipousuario=tipo_user,
            username=usuarios,
        )
        # Crea la cuenta para iniciar sesión
        usuario=User.objects.create(
            username=usuarios,email=correo,first_name=nombres,last_name=apellidos,is_staff=False
        )
        usuario.set_password(contrasena)
        usuario.save()
        usuario_grupo = Group.objects.get(name='VISITANTE')
        usuario_user = User.objects.get(username=usuarios)
        usuario_user.groups.add(usuario_grupo)
        usuario_user.groups.all()
    messages.success(request,'¡Felicidades ya se encuentra registrado!')    
    return redirect('/')

# Lista de funcionarios
@user_passes_test(is_funcionario_or_superuser_or_guardia)
def adminFuncionario(request):
    listaFuncionarios = Funcionario.objects.all().order_by('id')
    listaCargos = Cargo.objects.filter(estado = True).order_by('id')
    listaHorarios = Horario.objects.filter(estado = True).order_by('id')
    return render(request, 'adminFuncionarios.html', {'funcionarios': listaFuncionarios,'cargos': listaCargos, 'horarios':listaHorarios})

# Guarda un funcionario nuevo
@user_passes_test(is_superuser)
def registroFuncionario(request):
    try:
        nombres = request.POST['nombres'].upper()
        apellidos = request.POST['apellidos'].upper()
        cedula = request.POST['cedula']
        correo = request.POST['email']
        telefono = request.POST['telefono']
        cargo_id = int(request.POST['cargo'])
        ciudad = request.POST['ciudad'].upper()
        horarios = request.POST.getlist('horario')
        foto = foto_enviada(request)

        usuarios= correo

        if not foto:
            foto = Persona._meta.get_field('avatar').get_default()
        if not(validar_cedula(cedula)):
            messages.warning(request,'¡No se registro: Cedula invalidad!')
            return redirect('/adminFuncionarios')
        elif Persona.objects.filter(cedula=cedula).exists():
            messages.warning(request,'¡No se registro: La cedula ya existe!')
            return redirect('/adminFuncionarios')
        elif Persona.objects.filter(email=correo).exists():
            messages.warning(request,'¡No se registro: El email ya existe!')
            return redirect('/adminFuncionarios')
        else:
            persona = Persona.objects.create(
                    nombres=nombres,
                    apellidos=apellidos,
                    cedula=cedula,
                    email=correo,
                    telefono=telefono,
                    ciudad = ciudad,
                    avatar = foto,
                )
            cargo = Cargo.objects.get(id=cargo_id)

            # Lo guarda con su cargo y sus horarios
            funcionarios = Funcionario.objects.create(
                id_persona=persona,
                id_cargo=cargo,
            )
            funcionarios.horario.set(horarios)
            funcionarios.save()
            # Crea su cuenta. La primera contraseña es su cédula
            usuario=User.objects.create(
                username=usuarios,email=correo,first_name=nombres,last_name=apellidos,is_staff=False
            )
            usuario.set_password(cedula)
            usuario.save()
            # El rol depende del cargo
            if cargo.nombre=='GUARDIA':
                empleado_grupo = Group.objects.get(name='GUARDIA')
                tipo_user=TipoUsuario.objects.get(nombre='GUARDIA')
            else:
                empleado_grupo = Group.objects.get(name='FUNCIONARIO')
                tipo_user=TipoUsuario.objects.get(nombre='FUNCIONARIO')
            empleado_user = User.objects.get(username=usuarios)
            empleado_user.groups.add(empleado_grupo)
            empleado_user.groups.all()
            user = Usuario.objects.create(
                    id_persona=persona,
                    id_tipousuario=tipo_user,
                    username=usuarios,
                )
        messages.success(request,'¡Nuevo funcionario registrado!')
    except:
        messages.warning(request,'¡Error inesperado: No se registro el funcionario')
    return redirect('/adminFuncionarios')

# Pantalla para editar un funcionario
@user_passes_test(is_superuser)
def edicionFuncionario(request, id):
    funcionario = Funcionario.objects.get(id=id)
    personas = Persona.objects.all()
    cargo = Cargo.objects.filter(estado = True).order_by('id')
    horarios = Horario.objects.filter(estado = True).order_by('id')
    return render(request, 'edicionFuncionario.html', {'funcionario': funcionario, 'personas': personas, 'cargo': cargo, 'horarios':horarios})

# Guarda los cambios del funcionario
@user_passes_test(is_superuser)
def editarFuncionario(request):
    id = request.POST['funcionarioid']
    n_nombres = request.POST.get('nombres').upper()
    n_apellidos = request.POST.get('apellidos').upper()
    n_email = request.POST.get('email')
    n_telefono = request.POST.get('telefono')
    n_ciudad = request.POST.get('ciudad').upper()
    n_horario = request.POST.getlist('horario')
    n_avatar = foto_enviada(request)
    cargo=Cargo()
    cargo.id = int(request.POST.get('cargo'))
    nueva_cargo=cargo
    funcionario = Funcionario.objects.get(id=id)
    cargo = Cargo.objects.get(id=funcionario.id_cargo.id)
    imagen = funcionario.id_persona.avatar
    try:
        persona = funcionario.id_persona
        coreo_antiguo = funcionario.id_persona.email
        if not(persona.nombres == n_nombres and persona.apellidos == n_apellidos  and persona.email == n_email and persona.ciudad == n_ciudad and persona.telefono == n_telefono and persona.avatar == n_avatar):
            if Persona.objects.filter(email=n_email).exclude(id=funcionario.id_persona.id).exists():
                messages.warning(request,'¡No se registro: El correo ya existe!')
                return redirect('/adminFuncionarios')
            else:
                persona.nombres = n_nombres
                persona.apellidos = n_apellidos
                persona.email = n_email
                persona.telefono = n_telefono
                persona.ciudad = n_ciudad
                if not n_avatar:
                    persona.avatar = imagen
                else:
                    persona.avatar = n_avatar
                persona.save()
                funcionario.id_cargo = nueva_cargo
                funcionario.horario.set(n_horario)
                funcionario.estado = True
                funcionario.save()
        messages.success(request, 'Funcionario actualizado correctamente!')
        funcionario.estado = True
        funcionario.horario.set(n_horario)
        funcionario.save()
    except:
         messages.warning(request, '¡¡Error inesperado: No se actualizo el funcionario!')
    return redirect('/adminFuncionarios')

# No lo borra, solo lo deja inactivo
@user_passes_test(is_superuser)
def eliminarFuncionario(request, id):
    funcionario = Funcionario.objects.get(id=id)
    funcionario.estado=False
    funcionario.save()
    messages.success(request,'¡Funcionario eliminado con exito!')
    return redirect('/adminFuncionarios')


# Fechas en las que el funcionario ya no tiene turnos
@ensure_csrf_cookie
def obtener_fechas_funcionario(request):
    if request.method == 'POST':
        id_funcionario = request.POST.get('id_funcionario', '')
        try:
            fecha_actual = date.today()

            # Cuántos turnos tiene al día
            total_horarios = Funcionario.objects.get(id=id_funcionario).horario.count()

            # Días que ya tienen todos los turnos ocupados
            fechas_repetidas = Solicitud.objects.filter(
                id_funcionario__id=id_funcionario,
                fecha_reservada__gte=fecha_actual,  # Desde hoy
                estado = True
            ).values('fecha_reservada').annotate(
                total_solicitudes=Count('fecha_reservada')
            ).filter(
                total_solicitudes=total_horarios
            ).values_list('fecha_reservada', flat=True)
            
            # Las envía como 2026-12-30
            fechas_formateadas = [fecha.strftime('%Y-%m-%d') for fecha in fechas_repetidas]
            return JsonResponse({'success': True, 'fechas': list(fechas_formateadas)})
        except Funcionario.DoesNotExist:
            return JsonResponse({'success': False, 'error_message': 'ID de funcionario no proporcionado'})
    
    return JsonResponse({'success': False, 'error_message': 'Método no permitido'})

# Turnos libres de un funcionario en una fecha
@ensure_csrf_cookie
def obtener_horarios_funcionario(request):
    if request.method == 'POST':
        id_funcionario = request.POST.get('id_funcionario', '')
        fecha = datetime.strptime(request.POST.get('fecha', ''), "%y-%m-%d").strftime("%Y-%m-%d")
        try:
            # Visitas de ese día y turnos del funcionario
            solicitudes = Solicitud.objects.filter(id_funcionario=id_funcionario, fecha_reservada=fecha, estado = True)
            horariosF = Funcionario.objects.get(id=id_funcionario).horario.all()
            # Turnos ocupados
            horarios_formateados = [
                f'{datetime.strptime(h, "%H:%M").strftime("%H:%M")} - {datetime.strptime(m, "%H:%M").strftime("%H:%M")}'
                for solicitud in solicitudes
                for h, m in [re.findall(r'\b\d{1,2}:\d{2}\b', solicitud.horario)]
            ]
            # Todos sus turnos
            horarios_funcionario_formateados = [
                f'{horario.HorarioInicio.strftime("%H:%M")} - {horario.HorarioFin.strftime("%H:%M")}'
                for horario in horariosF
            ]

            # Quita los ocupados y ordena los que quedan
            conjunto1 = set(horarios_formateados)
            conjunto2 = set(horarios_funcionario_formateados)
            lista_horarios_no_repetidos = sorted(conjunto2 - conjunto1)
            
            # Separa la hora de inicio y la de fin
            horarios_json = [{'inicio': horario.split(' - ')[0], 'fin': horario.split(' - ')[1]} for horario in lista_horarios_no_repetidos]
            
            return JsonResponse({'success': True, 'horarios': horarios_json})
        except Funcionario.DoesNotExist:
            return JsonResponse({'success': False, 'error_message': 'Funcionario no encontrado'}, status=404)
    return JsonResponse({'success': False, 'error_message': 'No se recibieron datos válidos'})


# El visitante pide una visita
@require_POST
@user_passes_test(is_visitante_or_superuser)
def registroSolicitud(request):
    try:
        fecha = datetime.strptime(request.POST['fecha'], "%y-%m-%d").date()
        horario = request.POST['horario']
        # Queda a nombre de quien inició sesión
        visitante = Visitante.objects.get(id_persona=persona_de(request.user))
        funcionario = Funcionario.objects.get(id=request.POST['funcionario'], estado=True)

        problema = revisar_turno(funcionario, fecha, horario)
        if problema:
            messages.warning(request, f'¡No se registro: {problema}!')
            return redirect('/adminInicioView')

        Solicitud.objects.create(
            id_visitante = visitante,
            id_funcionario = funcionario,
            motivo = request.POST['motivo'].upper(),
            fecha_reservada = fecha,
            horario = horario,
            codigo_qr = generar_codigo(),
        )
        messages.success(request,'¡Solicitud registrada con exito!')
    except Exception:
        messages.warning(request,'¡Error inesperado: No se registro la solicitud')
        return redirect('/adminInicioView')
    return redirect('/solicitudes_visitante')

# Visitas que pidió el visitante
@user_passes_test(is_visitante_or_superuser)
def solicitudes_visitante(request):
    listaFuncionarios = Funcionario.objects.all().order_by('id')
    listaHorarios = Horario.objects.all()
    listaSolicitud = Solicitud.objects.filter(id_visitante__id_persona=persona_de(request.user)).order_by('-id')
    return render(request, 'solitud_Vistante.html', {'funcionarios': listaFuncionarios,'solicitudes': listaSolicitud, 'horarios':listaHorarios})

# Visitas que recibió el funcionario
@user_passes_test(is_funcionario_or_superuser_or_guardia)
def funcionario_solicitud(request):
    listaSolicitud = Solicitud.objects.filter(id_funcionario__id_persona=persona_de(request.user)).order_by('-id')
    return render(request, 'funcionario_solicitud.html', {'solicitudes':listaSolicitud})

# Solo responde el funcionario que recibió la solicitud o el administrador, y una sola vez
def solicitud_pendiente_de(user, id):
    solicitudes = Solicitud.objects.filter(estado_solicitud='pendiente')
    if not user.is_superuser:
        solicitudes = solicitudes.filter(id_funcionario__id_persona=persona_de(user))
    return get_object_or_404(solicitudes, id=id)

# Envía al visitante el correo con su código QR
def avisar_aprobacion(solicitud):
    rango_horario = solicitud.horario.split()
    hora_inicio = datetime.strptime(rango_horario[1], "%H:%M").strftime("%I:%M %p")
    hora_fin = datetime.strptime(rango_horario[3], "%H:%M").strftime("%I:%M %p")
    funcionario = solicitud.id_funcionario
    visitante = solicitud.id_visitante.id_persona
    data = {
        'funcionario':f'{funcionario.id_persona}.'.upper(),
        'cargo': funcionario.id_cargo.nombre,
        'visitante':f'{visitante}.'.upper(),
        'estado':'APROBADO',
        'fecha_reserva':solicitud.fecha_reservada,
        'hora_inicio':hora_inicio,
        'hora_fin':hora_fin,
    }
    return enviarCorreo(
        email_to=visitante.email,
        email_subject=f'[ATENCIÓN] CONFIRMACIÓN DE REUNION CON EL FUNCIONARIO {funcionario.id_persona}.'.upper(),
        email_body=render_to_string('correo.html', data),
        qr_image_data=generar_codigo_qr(solicitud.codigo_qr),
    )

# Mensaje para el funcionario, según si se envió el correo
def mensaje_aprobacion(enviado):
    if enviado:
        return '¡Visita aprobada! El visitante recibirá su código QR por correo.'
    return '¡Visita aprobada! El visitante puede ver su código QR en la pantalla Solicitudes.'

# Aprueba la visita
@user_passes_test(is_funcionario_or_superuser_or_guardia)
def aprobarSolicitud(request, id):
    solicitud = solicitud_pendiente_de(request.user, id)
    solicitud.estado_solicitud = 'aprobado'
    solicitud.save()
    messages.success(request, mensaje_aprobacion(avisar_aprobacion(solicitud)))
    return redirect('/funcionario_solicitud')

# Rechaza la visita y avisa por correo
@user_passes_test(is_funcionario_or_superuser_or_guardia)
def rechazarSolicitud(request, id):
    solicitud = solicitud_pendiente_de(request.user, id)
    solicitud.estado_solicitud = 'rechazado'
    solicitud.estado = False
    solicitud.save()
    funcionario = solicitud.id_funcionario
    data = {
        'funcionario':f'{funcionario.id_persona}.'.upper(),
        'cargo': funcionario.id_cargo.nombre,
        'visitante':f'{solicitud.id_visitante.id_persona}.'.upper(),
        'estado':'RECHAZADO',
    }
    enviarCorreo(
        email_to=solicitud.id_visitante.id_persona.email,
        email_subject=f'[ATENCIÓN] SOLICITUD DE REUNION DENEGADA CON EL FUNCIONARIO {funcionario.id_persona}.'.upper(),
        email_body=render_to_string('correoR.html', data),
    )
    messages.success(request, 'Solicitud rechazada.')
    return redirect('/funcionario_solicitud')

# El funcionario agenda una visita, que ya queda aprobada
@require_POST
@user_passes_test(is_funcionario_or_superuser_or_guardia)
def registroAgendamiento(request):
    try:
        fecha = datetime.strptime(request.POST['fecha'], "%y-%m-%d").date()
        horario = request.POST['horario']
        visitante = Visitante.objects.get(id=request.POST['visitante'])
        # Solo puede agendar para él mismo
        funcionario = Funcionario.objects.get(id_persona=persona_de(request.user), estado=True)

        problema = revisar_turno(funcionario, fecha, horario)
        if problema:
            messages.warning(request, f'¡No se registro: {problema}!')
            return redirect('/adminInicioView')

        solicitud = Solicitud.objects.create(
            id_visitante = visitante,
            id_funcionario = funcionario,
            motivo = request.POST['motivo'].upper(),
            fecha_reservada = fecha,
            horario = horario,
            codigo_qr = generar_codigo(),
            estado_solicitud = 'aprobado',
        )
        messages.success(request, mensaje_aprobacion(avisar_aprobacion(solicitud)))
    except Exception:
        messages.warning(request,'¡Error inesperado: No se registro la reserva')
        return redirect('/adminInicioView')
    return redirect('/funcionario_solicitud')

# Muestra el QR de una visita aprobada. Solo lo ven el visitante, el funcionario y el administrador
def codigo_qr(request, id):
    solicitud = get_object_or_404(Solicitud, id=id, estado_solicitud='aprobado')
    permitidas = (solicitud.id_visitante.id_persona, solicitud.id_funcionario.id_persona)
    if not (request.user.is_superuser or persona_de(request.user) in permitidas):
        raise Http404
    respuesta = HttpResponse(generar_codigo_qr(solicitud.codigo_qr), content_type='image/jpeg')
    respuesta['Cache-Control'] = 'private, no-store'  # Para que el navegador no guarde una copia
    return respuesta


# Recibe el código que leyó la cámara y registra la entrada
@csrf_exempt  # La cámara no puede enviar el token CSRF
def procesar_qr(request):
    if request.method == 'POST':
        qr_code = request.POST.get('qr_code', '')
        try:
            # Busca la visita con ese código
            solicitud = Solicitud.objects.get(codigo_qr=qr_code)

            # Cada código sirve una sola vez
            if solicitud.estado_solicitud == 'pendiente':
                return JsonResponse({'success': False, 'message': 'La visita todavía no está aprobada.', 'estado_cambiado': False})
            elif solicitud.estado:
                solicitud.estado = False
                solicitud.estado_solicitud = 'procesado'
                solicitud.save()
                
                registroVisita = ResgistroVisita.objects.create(
                    id_solicitud=solicitud,

                ) 
                return JsonResponse({'success': True, 'message': 'QR Code procesado exitosamente.', 'estado_cambiado': True, 'solicitud_id': solicitud.id})
            else:
                return JsonResponse({'success': False, 'message': 'El QR Code ya ha sido procesado anteriormente.', 'estado_cambiado': False})
        except Solicitud.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'El QR Code no existe en las solicitudes.', 'estado_cambiado': False})
    
    return JsonResponse({'success': False, 'message': 'El QR Code no existe en las solicitudes.', 'estado_cambiado': False})



# Pantalla del guardia para escribir el código del QR
@user_passes_test(is_guardia_or_superuser)
def escaner(request):
    return render(request, 'escaner.html', {'escaner_url': setting.ESCANER_URL})


# Lista de entradas
@user_passes_test(is_guardia_or_superuser)
def historial(request):
    historialVisitas = ResgistroVisita.objects.all().order_by('-id')

    return render(request, 'registroVisitantes.html', {'historial': historialVisitas})
