# Archivo con el que el servidor enciende la página
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Visitas.settings')

application = get_wsgi_application()
