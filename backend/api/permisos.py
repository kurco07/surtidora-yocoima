"""Quién puede usar el panel y qué puede ver o cambiar en él.

- Administrador: todo lo de su empresa, en las sedes a las que tiene acceso
  (el dueño tiene acceso a todas).
- Gerente de sede: solo sus sedes; ve el catálogo y los precios pero no los
  modifica, y no gestiona el personal (decisión del dueño).
- Encargado de despacho: solo la bandeja de pedidos de sus sedes, si la
  empresa tiene el área de despacho activada.
- Cajero: además del POS, la bandeja de pedidos si la empresa lo permite.
"""

from rest_framework import status

from usuarios.models import ROLES_PANEL, Rol

from .views import error, puede_atender_pedidos


def exigir_panel(usuario):
    if usuario.es_plataforma or not usuario.rol or usuario.rol.nombre not in ROLES_PANEL:
        return error('El panel es solo para administradores y gerentes de sede.', status.HTTP_403_FORBIDDEN)
    return None


def exigir_pedidos(usuario):
    """La bandeja de pedidos: administrador y gerente; el encargado de
    despacho y el cajero según la configuración de la empresa."""
    if not puede_atender_pedidos(usuario):
        return error('Tu rol no atiende los pedidos online en esta tienda.', status.HTTP_403_FORBIDDEN)
    return None


def puede_editar_catalogo(usuario):
    return bool(usuario.rol) and usuario.rol.nombre == Rol.ADMINISTRADOR


def exigir_editar_catalogo(usuario):
    if not puede_editar_catalogo(usuario):
        return error('Solo el administrador puede modificar el catálogo y los precios.', status.HTTP_403_FORBIDDEN)
    return None


def exigir_administrador(usuario):
    """El personal (crear empleados, roles, sedes, claves) es solo del administrador."""
    if not puede_editar_catalogo(usuario):
        return error('Solo el administrador puede gestionar el personal.', status.HTTP_403_FORBIDDEN)
    return None


def sedes_visibles(request):
    """(sedes que puede ver, sede elegida en ?sede= o None, respuesta de error o None).

    Sin ?sede= se usan todas las sedes del usuario; una sede que no es suya
    se rechaza en lugar de ignorarse, para que nunca se muestren datos ajenos."""
    sedes = request.user.sedes_permitidas().filter(activa=True)
    sede_id = request.query_params.get('sede')
    if not sede_id:
        return sedes, None, None
    sede = sedes.filter(pk=sede_id).first()
    if sede is None:
        return None, None, error('No tienes acceso a esa sede.', status.HTTP_403_FORBIDDEN)
    return sedes.filter(pk=sede.pk), sede, None


def datos_sedes(sedes):
    return [{'id': str(s.id), 'nombre': s.nombre} for s in sedes]
