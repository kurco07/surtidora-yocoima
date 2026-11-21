"""Bandeja de pedidos del panel (maqueta mockup-admin-pedidos.html, HU17).

La atienden el encargado de despacho, el gerente y el administrador, cada uno
en sus sedes: ven los pedidos (online y de mostrador), revisan el
comprobante, aprueban o rechazan el pago y avanzan el pedido."""

from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.http import FileResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from ventas import pedidos as servicio
from ventas.comprobantes import abrir_comprobante
from tenants.models import ConfiguracionTienda
from ventas.models import Pago, Venta
from .panel import inicio_del_dia
from .permisos import datos_sedes, exigir_pedidos, sedes_visibles
from .productos import errores_de
from .views import dinero, error, numero

E = Venta.Estado
MAXIMO = 100

# Filtros de la maqueta: grupo -> estados.
GRUPOS = {
    'pendientes': [E.PENDIENTE],
    'aprobados': [E.APROBADO],
    'en_empaque': [E.EN_EMPAQUE],
    'listos': [E.LISTO_DESPACHO],
    'en_camino': [E.EN_CAMINO],
    'entregados': [E.ENTREGADO, E.COMPLETADA],
    'cancelados': [E.CANCELADA],
}

TEXTOS_ACCION = {
    'aprobar': 'Aprobar pago',
    'confirmar': 'Confirmar pedido',
    'rechazar': 'Rechazar pago',
    'empaque': 'Pasar a empaque',
    'listo': 'Marcar como listo',
    'en_camino': 'Salió a entregar',
    'entregado': 'Marcar como entregado',
    'cancelar': 'Cancelar pedido',
}


def estado_texto(venta):
    if venta.estado == E.PENDIENTE and venta.canal == Venta.Canal.ECOMMERCE:
        return 'Por confirmar (paga al retirar)' if venta.pagar_al_retirar else 'Pago por verificar'
    retiro = venta.canal == Venta.Canal.ECOMMERCE and venta.tipo_entrega == Venta.TipoEntrega.RETIRO_TIENDA
    if venta.estado == E.LISTO_DESPACHO and retiro:
        return 'Listo · cobrar al retirar' if venta.pagar_al_retirar else 'Listo para retirar'
    if venta.estado == E.ENTREGADO and retiro:
        return 'Retirado'
    return venta.get_estado_display()


def acciones(venta):
    """Qué botones ofrece el detalle según el estado del pedido. Sin área de
    despacho no hay "en empaque" ni "en camino": de listo pasa a entregado."""
    if venta.canal != Venta.Canal.ECOMMERCE:
        return []
    delivery = venta.tipo_entrega == Venta.TipoEntrega.DELIVERY
    con_despacho = ConfiguracionTienda.actual().despacho_activo
    if delivery:
        al_estar_listo = ['en_camino' if con_despacho else 'entregado', 'cancelar']
    else:
        al_estar_listo = ([] if venta.pagar_al_retirar else ['entregado']) + ['cancelar']
    por_estado = {
        E.PENDIENTE: ['confirmar' if venta.pagar_al_retirar else 'aprobar', 'rechazar'],
        E.APROBADO: (['empaque'] if con_despacho else []) + ['listo', 'cancelar'],
        E.EN_EMPAQUE: ['listo', 'cancelar'],
        E.LISTO_DESPACHO: al_estar_listo,
        E.EN_CAMINO: ['entregado', 'cancelar'],
    }
    textos = {**TEXTOS_ACCION, 'entregado': 'Marcar como entregado' if delivery else 'Marcar como retirado'}
    return [{'id': a, 'texto': textos[a]} for a in por_estado.get(venta.estado, [])]


def fila(venta):
    return {
        'id': str(venta.id),
        'numero': venta.numero,
        'canal': venta.canal,
        'sede': venta.sede.nombre,
        'cliente': venta.cliente.nombre if venta.cliente else None,
        'tipo_cliente': venta.tipo_cliente.nombre,
        'tipo_entrega': venta.tipo_entrega,
        'items': venta.items,
        'total': dinero(venta.total),
        'estado': venta.estado,
        'estado_texto': estado_texto(venta),
        'pagar_al_retirar': venta.pagar_al_retirar,
        'fecha': venta.fecha,
    }


def pendientes(sedes):
    return Venta.objects.filter(sede__in=sedes, canal=Venta.Canal.ECOMMERCE, estado=E.PENDIENTE)


@api_view(['GET'])
def lista(request):
    denegado = exigir_pedidos(request.user)
    if denegado:
        return denegado
    sedes, sede, denegado = sedes_visibles(request)
    if denegado:
        return denegado
    grupo = request.query_params.get('estado') or 'todos'
    ventas = Venta.objects.filter(sede__in=sedes)
    hoy = ventas.filter(fecha__gte=inicio_del_dia(timezone.localdate()))
    resumen_hoy = hoy.aggregate(
        total=Count('id'),
        online=Count('id', filter=Q(canal=Venta.Canal.ECOMMERCE)),
        mostrador=Count('id', filter=Q(canal=Venta.Canal.MOSTRADOR)),
    )
    filtradas = ventas.filter(estado__in=GRUPOS[grupo]) if grupo in GRUPOS else ventas
    # Más recientes primero, como la maqueta.
    filtradas = (
        filtradas.select_related('cliente', 'tipo_cliente', 'sede')
        .annotate(items=Count('detalles__producto', distinct=True))
        .order_by('-fecha')[:MAXIMO]
    )
    return Response(
        {
            'sedes': datos_sedes(request.user.sedes_permitidas().filter(activa=True)),
            'sede': str(sede.id) if sede else None,
            'estado': grupo,
            'estadisticas': {
                'hoy': resumen_hoy['total'],
                'online_hoy': resumen_hoy['online'],
                'mostrador_hoy': resumen_hoy['mostrador'],
                'pendientes': pendientes(sedes).count(),
            },
            'pedidos': [fila(v) for v in filtradas],
        }
    )


@api_view(['GET'])
def contador(request):
    """Pedidos online esperando aprobación (para el aviso del menú)."""
    denegado = exigir_pedidos(request.user)
    if denegado:
        return denegado
    return Response({'pendientes': pendientes(request.user.sedes_permitidas()).count()})


def buscar(request, pk):
    return (
        Venta.objects.filter(pk=pk, sede__in=request.user.sedes_permitidas())
        .select_related('cliente', 'tipo_cliente', 'sede', 'direccion_entrega', 'usuario')
        .first()
    )


def detalle(venta):
    pago = venta.pagos.filter(tipo=Pago.Tipo.COBRO).select_related('validado_por').first()
    lineas = venta.detalles.select_related('producto', 'lote').order_by('producto__nombre')
    cliente = venta.cliente
    direccion = venta.direccion_entrega
    tasa = venta.tasa_cambio_aplicada
    venta.items = lineas.values('producto').distinct().count()
    return {
        **fila(venta),
        'cliente': {
            'nombre': cliente.nombre,
            'telefono': cliente.telefono,
            'email': cliente.email,
            'documento': cliente.documento,
        }
        if cliente
        else None,
        'direccion': {'alias': direccion.alias, 'direccion': direccion.direccion, 'referencia': direccion.referencia}
        if direccion
        else None,
        'lineas': [
            {
                'nombre': d.producto.nombre,
                'cantidad': numero(d.cantidad),
                'unidad': d.producto.unidad_medida if d.producto.tipo_venta == 'fraccionado' else 'uds',
                'precio': dinero(d.precio_unitario),
                'subtotal': dinero(d.subtotal),
                'lote': d.lote.numero_lote if d.lote else None,
            }
            for d in lineas
        ],
        'subtotal': dinero(venta.subtotal),
        'costo_envio': dinero(venta.costo_envio),
        'tasa': numero(tasa) if tasa else None,
        'total_bs': dinero(venta.total * tasa) if tasa else None,
        'pago': {
            'metodo': pago.get_metodo_pago_display(),
            'moneda': pago.moneda,
            'monto': dinero(pago.monto),
            'referencia': pago.referencia,
            'validado': pago.validado,
            'validado_por': pago.validado_por.nombre if pago.validado_por else None,
            'tiene_comprobante': bool(pago.comprobante_url),
        }
        if pago
        else None,
        'cajero': venta.usuario.nombre if venta.usuario else None,
        'observaciones': venta.observaciones,
        'motivo_cancelacion': venta.motivo_cancelacion,
        'historial': venta.nota_interna.splitlines() if venta.nota_interna else [],
        'acciones': acciones(venta),
    }


@api_view(['GET'])
def pedido(request, pk):
    denegado = exigir_pedidos(request.user)
    if denegado:
        return denegado
    venta = buscar(request, pk)
    if venta is None:
        return error('Ese pedido no existe o no es de tus sedes.', status.HTTP_404_NOT_FOUND)
    return Response(detalle(venta))


@api_view(['GET'])
def comprobante(request, pk):
    denegado = exigir_pedidos(request.user)
    if denegado:
        return denegado
    venta = buscar(request, pk)
    pago = venta.pagos.filter(tipo=Pago.Tipo.COBRO).first() if venta else None
    archivo = abrir_comprobante(pago.comprobante_url if pago else None)
    if archivo is None:
        return error('Ese pedido no tiene comprobante.', status.HTTP_404_NOT_FOUND)
    return FileResponse(open(archivo[0], 'rb'), content_type=archivo[1])


@api_view(['POST'])
def accion(request, pk):
    """{accion: aprobar|confirmar|rechazar|empaque|listo|en_camino|entregado|cancelar, motivo}"""
    denegado = exigir_pedidos(request.user)
    if denegado:
        return denegado
    venta = buscar(request, pk)
    if venta is None:
        return error('Ese pedido no existe o no es de tus sedes.', status.HTTP_404_NOT_FOUND)
    que = request.data.get('accion')
    if que not in [a['id'] for a in acciones(venta)]:
        return error('Esa acción no está disponible para este pedido.', status.HTTP_409_CONFLICT)
    try:
        if que in ('aprobar', 'confirmar'):
            servicio.aprobar(venta, request.user)
        elif que == 'rechazar':
            servicio.rechazar(venta, request.user, request.data.get('motivo'))
        elif que == 'cancelar':
            servicio.cancelar(venta, request.user, request.data.get('motivo'))
        else:
            servicio.avanzar(venta, request.user, que)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    return Response(detalle(buscar(request, pk)))
