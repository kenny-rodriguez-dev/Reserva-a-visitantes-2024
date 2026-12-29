# Configuración del proyecto

from pathlib import Path
import os
import environ
import dj_database_url

# Carpeta del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Lee las claves del archivo .env. Ese archivo no se sube a GitHub
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))
# Para pedir cada clave por su nombre
env = environ.Env()


# Clave secreta de Django
SECRET_KEY = env('SECRET_KEY')

# Muestra los errores con detalle. Solo se usa en la computadora
DEBUG = env.bool('DEBUG', default=False)

# Modo demo: usa datos inventados y los reinicia cada vez que se enciende el servidor
MODO_DEMO = env.bool('MODO_DEMO', default=False)

# Dirección de la cámara ESP32-CAM, por ejemplo http://192.168.1.18. Es opcional
ESCANER_URL = env('ESCANER_URL', default='')

# Direcciones donde se puede abrir la página
ALLOWED_HOSTS = ['*'] if DEBUG else env.list('ALLOWED_HOSTS', default=['127.0.0.1', 'localhost'])

# Render pone aquí la dirección de la página
RENDER_EXTERNAL_HOSTNAME = env('RENDER_EXTERNAL_HOSTNAME', default='')
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
    CSRF_TRUSTED_ORIGINS = [f'https://{RENDER_EXTERNAL_HOSTNAME}']
    # Le avisa a Django que la visita llegó por https
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True


# Aplicaciones que usa el proyecto

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'solicitudes',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware', # Muestra los estilos y las imágenes
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'Visitas.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': ['templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'solicitudes.contexto.modo_demo',
            ],
        },
    },
]

WSGI_APPLICATION = 'Visitas.wsgi.application'


# Base de datos

DATABASES = {
    # La dirección está en DATABASE_URL
    'default': dj_database_url.config(
        conn_max_age=600,           # Usa la misma conexión por un rato para ir más rápido
        conn_health_checks=True,    # Si se cortó la conexión, abre otra
    )
}


# Reglas de las contraseñas

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Idioma y hora de Ecuador

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'America/Guayaquil'

USE_I18N = True

USE_TZ = True


# Estilos, JavaScript e imágenes

STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')

STATICFILES_DIRS = [
    os.path.join(BASE_DIR, "Visitas/static"),
]

# WhiteNoise los muestra cuando la página está en línea
STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'

# Fotos que suben las personas
MEDIA_URL='/media/'
MEDIA_ROOT= os.path.join(BASE_DIR,'media')


# Tipo de número para los id

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = '/'
# A dónde va después de iniciar sesión
LOGIN_REDIRECT_URL='/adminInicioView'
# A dónde va al cerrar sesión
LOGOUT_REDIRECT_URL='/'
