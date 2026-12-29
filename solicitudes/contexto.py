from django.conf import settings


# Avisa a todas las pantallas si es la demo
def modo_demo(request):
    return {'modo_demo': settings.MODO_DEMO}
