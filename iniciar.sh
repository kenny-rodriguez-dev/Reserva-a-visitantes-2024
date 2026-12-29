#!/usr/bin/env bash
# Render usa este archivo para encender la página
set -e                                      # Si algo falla, se detiene
python manage.py migrate --noinput          # Crea o actualiza las tablas
if [ "$MODO_DEMO" = "True" ]; then
  python manage.py datos_demo               # Deja la demo como nueva
fi
exec gunicorn Visitas.wsgi:application      # Enciende la aplicación
