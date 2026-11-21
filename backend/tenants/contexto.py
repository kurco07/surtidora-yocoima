"""Qué empresa (tenant) está activa en este momento.

El aislamiento tiene dos capas que siempre se mueven juntas:

1. Django: los managers de los modelos con tenant filtran solos por la
   empresa activa (ver `TenantManager`).
2. PostgreSQL: las políticas RLS leen las variables de sesión
   `app.tenant_id` y `app.es_plataforma`, así que aunque una consulta del
   código olvide filtrar, la base de datos no devuelve filas de otra empresa.

Estados posibles:
- Empresa activa (`tenant_id` con valor): solo se ven sus datos.
- Plataforma (`plataforma=True`): se ve todo. Es el estado de los comandos
  de consola, las migraciones y el superusuario de la plataforma.
- Anónimo (ninguno de los dos): no se ve ningún dato con tenant.
"""

from contextlib import contextmanager
from contextvars import ContextVar

from django.db import connection

# Fuera de una petición web (consola, comandos, migraciones) se opera como
# plataforma. El middleware fija el estado real en cada petición.
_estado = ContextVar('tenant_estado', default=(None, True))


def estado():
    """Devuelve (tenant_id, es_plataforma)."""
    return _estado.get()


def tenant_id_actual():
    return _estado.get()[0]


def fijar_en_bd(tenant_id, plataforma, conexion=None):
    """Copia el estado a las variables de sesión que leen las políticas RLS."""
    conexion = conexion or connection
    if conexion.vendor != 'postgresql':
        return
    with conexion.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.tenant_id', %s, false),"
            " set_config('app.es_plataforma', %s, false)",
            [str(tenant_id) if tenant_id else '', 'on' if plataforma else 'off'],
        )


@contextmanager
def usar_tenant(tenant_id=None, *, plataforma=False):
    """Activa una empresa (o la plataforma) mientras dure el bloque `with`.

        with usar_tenant(yocoima.id):
            Producto.objects.all()   # solo productos de Yocoima
    """
    token = _estado.set((tenant_id, plataforma))
    fijar_en_bd(tenant_id, plataforma)
    try:
        yield
    finally:
        _estado.reset(token)
        fijar_en_bd(*_estado.get())
