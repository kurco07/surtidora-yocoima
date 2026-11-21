"""Configuración del panel (maqueta mockup-admin-configuracion.html).

El administrador ve y cambia todo: datos del negocio, tienda online y quién
atiende los pedidos. El gerente solo ve y registra la tasa de cambio de sus
sedes (cambia varias veces al día)."""

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from caja.models import TasaCambio
from tenants.models import ConfiguracionTienda, PersonalizacionMarca
from tenants.servicios import guardar_configuracion, registrar_tasa
from .lotes import por_id
from .permisos import exigir_administrador, exigir_panel, puede_editar_catalogo
from .productos import errores_de
from .views import numero

HISTORIAL_TASAS = 5


def datos_tasas(sedes):
    resultado = []
    for sede in sedes:
        tasas = list(TasaCambio.objects.filter(sede=sede).select_related('usuario').order_by('-vigente_desde')[:HISTORIAL_TASAS])
        resultado.append(
            {
                'id': str(sede.id),
                'nombre': sede.nombre,
                'historial': [
                    {
                        'tasa': numero(t.tasa),
                        'fuente': t.fuente,
                        'desde': t.vigente_desde,
                        'usuario': t.usuario.nombre if t.usuario else None,
                    }
                    for t in tasas
                ],
            }
        )
    return resultado


def datos_configuracion(request):
    usuario = request.user
    sedes = usuario.sedes_permitidas().filter(activa=True).order_by('nombre')
    datos = {'puede_editar': puede_editar_catalogo(usuario), 'tasas': datos_tasas(sedes)}
    if not datos['puede_editar']:
        return datos
    config = ConfiguracionTienda.actual()
    marca = PersonalizacionMarca.objects.first()
    datos.update(
        {
            'negocio': {
                'nombre': marca.nombre_mostrado if marca else request.user.tenant.nombre,
                'rif': config.rif,
                'telefono': config.telefono,
                'direccion': config.direccion,
                'horario': config.horario,
            },
            'tienda': {
                'delivery_activo': config.delivery_activo,
                'costo_delivery': numero(config.costo_delivery),
                'efectivo_al_retirar': config.efectivo_al_retirar,
                'pago_movil': config.pago_movil,
                'transferencia': config.transferencia,
                'zelle': config.zelle,
                'enlace': f'/tienda/{request.user.tenant.slug}',
            },
            'pedidos': {
                'cajero_aprueba_pedidos': config.cajero_aprueba_pedidos,
                'despacho_activo': config.despacho_activo,
            },
        }
    )
    return datos


@api_view(['GET', 'PUT'])
def configuracion(request):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    if request.method == 'PUT':
        denegado = exigir_administrador(request.user)
        if denegado:
            return denegado
        try:
            guardar_configuracion(request.data, request.user.tenant)
        except ValidationError as exc:
            return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    return Response(datos_configuracion(request))


@api_view(['POST'])
def tasa(request):
    """Nueva tasa del día de una sede del usuario (administrador o gerente)."""
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    sede = por_id(request.user.sedes_permitidas().filter(activa=True), request.data.get('sede'))
    if sede is None:
        return Response(
            {'detalle': 'Elige una de tus sedes.', 'campos': {'sede': 'Elige una de tus sedes.'}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        registrar_tasa(sede, request.user, request.data)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    return Response(datos_configuracion(request), status=status.HTTP_201_CREATED)
