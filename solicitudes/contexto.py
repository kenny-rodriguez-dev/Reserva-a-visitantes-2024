from django.conf import settings


def modo_demo(request):
    """Le dice a todas las pantallas si la aplicación está en modo demo."""
    return {'modo_demo': settings.MODO_DEMO}
