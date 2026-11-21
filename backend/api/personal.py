"""API del personal en el panel (maqueta mockup-admin-personal.html, HU4).

Solo el administrador: el gerente de sede no crea ni edita empleados
(decisión del dueño). Un administrador con algunas sedes solo ve y gestiona
al personal de esas sedes."""

from django.core.exceptions import ValidationError
from django.db.models import Q
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from usuarios.models import Rol, Turno, Usuario
from usuarios.servicios import eliminar_empleado, guardar_empleado, restablecer_clave, roles_disponibles, turno_abierto
from .lotes import por_id
from .permisos import datos_sedes, exigir_administrador, exigir_panel
from .productos import errores_de
from .views import error

# Qué interfaces abre cada rol (texto del editor).
ACCESOS = {
    Rol.ADMINISTRADOR: 'Panel de administración completo y punto de venta.',
    Rol.GERENTE: 'Panel de su sede (sin precios ni personal) y punto de venta.',
    Rol.CAJERO: 'Punto de venta (POS).',
    Rol.ALMACENISTA: 'App de almacén.',
    Rol.REPARTIDOR: 'App del repartidor.',
    Rol.ENCARGADO_DESPACHO: 'Panel de despacho.',
}


def empleados_visibles(admin):
    """Con todas las sedes: toda la empresa. Con algunas: quien trabaje en
    alguna de ellas (no los que tienen acceso a todas, que están por encima)."""
    empleados = Usuario.objects.filter(tenant_id=admin.tenant_id).select_related('rol')
    if admin.acceso_todas_sedes:
        return empleados
    return empleados.filter(
        Q(asignaciones_sede__sede__in=admin.sedes_permitidas()) & Q(acceso_todas_sedes=False) | Q(pk=admin.pk)
    ).distinct()


def datos(empleado, admin):
    sedes = list(empleado.sedes.order_by('nombre'))
    abierto = turno_abierto(empleado)
    return {
        'id': str(empleado.id),
        'nombre': empleado.nombre,
        'email': empleado.email,
        'rol': empleado.rol.nombre if empleado.rol else None,
        'telefono': empleado.telefono,
        'turno': empleado.turno,
        'fecha_ingreso': empleado.fecha_ingreso,
        'activo': empleado.is_active,
        'acceso_todas_sedes': empleado.acceso_todas_sedes,
        'sedes': [str(s.id) for s in sedes],
        'sedes_nombres': [s.nombre for s in sedes],
        'caja_abierta': abierto.caja.nombre if abierto else None,
        'acceso': ACCESOS.get(empleado.rol.nombre if empleado.rol else None),
        'es_usted': empleado.pk == admin.pk,
    }


def denegado_para(request):
    return exigir_panel(request.user) or exigir_administrador(request.user)


@api_view(['GET', 'POST'])
def personal(request):
    denegado = denegado_para(request)
    if denegado:
        return denegado
    admin = request.user
    if request.method == 'POST':
        return guardar(request.data, admin)

    empleados = list(empleados_visibles(admin).prefetch_related('sedes').order_by('nombre'))
    return Response(
        {
            'estadisticas': {
                'total': len(empleados),
                'activos': sum(1 for e in empleados if e.is_active),
                'inactivos': sum(1 for e in empleados if not e.is_active),
            },
            'roles': [{'nombre': nombre, 'acceso': ACCESOS.get(nombre)} for nombre in sorted(roles_disponibles())],
            'turnos': [{'id': valor, 'nombre': nombre} for valor, nombre in Turno.choices],
            'sedes': datos_sedes(admin.sedes_permitidas().filter(activa=True)),
            'puede_dar_todas_sedes': admin.acceso_todas_sedes,
            'empleados': [
                {
                    'id': str(e.id),
                    'nombre': e.nombre,
                    'rol': e.rol.nombre if e.rol else None,
                    'turno': e.get_turno_display() if e.turno else None,
                    'telefono': e.telefono,
                    'activo': e.is_active,
                    'sedes': 'Todas las sedes' if e.acceso_todas_sedes else ', '.join(s.nombre for s in e.sedes.all()),
                    'es_usted': e.pk == admin.pk,
                }
                for e in empleados
            ],
        }
    )


def guardar(datos_formulario, admin, empleado=None):
    try:
        empleado, clave = guardar_empleado(datos_formulario, admin, empleado)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    respuesta = datos(empleado, admin)
    if clave:
        respuesta['clave_provisional'] = clave
    return Response(respuesta, status=status.HTTP_201_CREATED if clave else status.HTTP_200_OK)


def buscar(request, pk):
    return por_id(empleados_visibles(request.user), pk)


@api_view(['GET', 'PUT', 'DELETE'])
def empleado(request, pk):
    denegado = denegado_para(request)
    if denegado:
        return denegado
    item = buscar(request, pk)
    if item is None:
        return error('Ese empleado no existe o no es de tus sedes.', status.HTTP_404_NOT_FOUND)
    if request.method == 'PUT':
        return guardar(request.data, request.user, item)
    if request.method == 'DELETE':
        try:
            eliminar_empleado(item, request.user)
        except ValidationError as exc:
            return Response(errores_de(exc), status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)
    return Response(datos(item, request.user))


@api_view(['POST'])
def clave(request, pk):
    """Genera una clave provisional nueva (para quien la olvidó)."""
    denegado = denegado_para(request)
    if denegado:
        return denegado
    item = buscar(request, pk)
    if item is None:
        return error('Ese empleado no existe o no es de tus sedes.', status.HTTP_404_NOT_FOUND)
    return Response({'clave_provisional': restablecer_clave(item)})
