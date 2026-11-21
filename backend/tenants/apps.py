from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _estado_inicial(sender, connection, **kwargs):
    # Cada conexión nueva arranca con el estado del contexto actual (fuera de
    # una petición: plataforma). El middleware lo ajusta en cada petición.
    from . import contexto

    contexto.fijar_en_bd(*contexto.estado(), conexion=connection)


class TenantsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'tenants'
    verbose_name = 'plataforma'

    def ready(self):
        connection_created.connect(_estado_inicial, dispatch_uid='tenants_estado_inicial')
