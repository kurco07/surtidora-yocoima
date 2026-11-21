"""API de movimientos de inventario en el panel (maqueta
mockup-admin-movimientos.html): el libro de auditoría y los ajustes manuales
(mermas y correcciones de conteo). Todo limitado a las sedes del usuario."""

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from inventario.models import Lote, MovimientoInventario, TipoMovimiento
from inventario.servicios import registrar_ajuste
from .lotes import por_id
from .panel import inicio_del_dia
from .permisos import datos_sedes, exigir_panel, sedes_visibles
from .productos import errores_de, unidad_corta
from .views import numero

MOVIMIENTOS_VISIBLES = 100

# Filtros de la maqueta: grupo -> tipos de movimiento.
GRUPOS = {
    'entradas': [TipoMovimiento.ENTRADA],
    'ventas': [TipoMovimiento.VENTA],
    'fraccionamientos': [TipoMovimiento.FRACCIONAMIENTO_SALIDA, TipoMovimiento.FRACCIONAMIENTO_ENTRADA],
    'ajustes': [TipoMovimiento.MERMA, TipoMovimiento.AJUSTE],
}


def referencia(movimiento):
    """Qué originó el movimiento, en palabras."""
    lote = movimiento.lote
    tipo = movimiento.tipo_movimiento
    if tipo == TipoMovimiento.VENTA and movimiento.venta:
        canal = 'Online' if movimiento.venta.canal == 'ecommerce' else 'Mostrador'
        return f'Venta #{movimiento.venta.numero} · {canal}'
    if tipo == TipoMovimiento.MERMA and movimiento.merma:
        texto = f'Merma: {movimiento.merma.get_causa_display().lower()}'
        return f'{texto} · {movimiento.observaciones}' if movimiento.observaciones else texto
    if tipo == TipoMovimiento.AJUSTE:
        return f'Motivo: {movimiento.observaciones}' if movimiento.observaciones else 'Ajuste manual'
    if movimiento.fraccionamiento:
        hecho = movimiento.fraccionamiento
        if tipo == TipoMovimiento.FRACCIONAMIENTO_SALIDA:
            unidades = numero(hecho.cantidad_resultante_generada)
            return f'Lote {lote.numero_lote} → {unidades} uds de {hecho.lote_resultante.producto.nombre}'
        return f'Desde lote {hecho.lote_origen.numero_lote} de {hecho.lote_origen.producto.nombre}'
    if tipo == TipoMovimiento.ENTRADA and lote.proveedor:
        return f'Lote {lote.numero_lote} · {lote.proveedor.nombre}'
    return f'Lote {lote.numero_lote}'


def fila(movimiento):
    lote = movimiento.lote
    return {
        'id': str(movimiento.id),
        'tipo': movimiento.tipo_movimiento,
        'tipo_texto': movimiento.get_tipo_movimiento_display(),
        'producto_id': str(lote.producto_id),
        'producto': lote.producto.nombre,
        'lote': lote.numero_lote,
        'sede': lote.sede.nombre,
        'cantidad': numero(movimiento.cantidad),
        'unidad': unidad_corta(lote.producto),
        'referencia': referencia(movimiento),
        'responsable': movimiento.usuario.nombre if movimiento.usuario else None,
        'fecha': movimiento.fecha,
    }


@api_view(['GET'])
def movimientos(request):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    sedes, sede, denegado = sedes_visibles(request)
    if denegado:
        return denegado
    grupo = request.query_params.get('tipo') or 'todos'
    if grupo != 'todos' and grupo not in GRUPOS:
        grupo = 'todos'

    base = MovimientoInventario.objects.filter(lote__sede__in=sedes)
    hoy = base.filter(fecha__gte=inicio_del_dia(timezone.localdate()))

    lista = base
    if grupo != 'todos':
        lista = lista.filter(tipo_movimiento__in=GRUPOS[grupo])
    texto = (request.query_params.get('q') or '').strip()
    if texto:
        lista = lista.filter(Q(lote__producto__nombre__icontains=texto) | Q(lote__numero_lote__icontains=texto))
    total = lista.count()
    lista = lista.select_related(
        'lote__producto', 'lote__sede', 'lote__proveedor', 'usuario', 'venta', 'merma',
        'fraccionamiento__lote_origen__producto', 'fraccionamiento__lote_resultante__producto',
    ).order_by('-fecha')[:MOVIMIENTOS_VISIBLES]

    return Response(
        {
            'sedes': datos_sedes(request.user.sedes_permitidas().filter(activa=True)),
            'sede': str(sede.id) if sede else None,
            'tipo': grupo,
            'estadisticas': {
                'hoy': hoy.count(),
                'ventas_hoy': hoy.filter(tipo_movimiento=TipoMovimiento.VENTA).count(),
                'mermas_hoy': hoy.filter(tipo_movimiento__in=GRUPOS['ajustes']).count(),
            },
            'total': total,
            'movimientos': [fila(m) for m in lista],
        }
    )


@api_view(['POST'])
def ajuste(request):
    """Merma o corrección de conteo sobre un lote de las sedes del usuario."""
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    sedes = request.user.sedes_permitidas().filter(activa=True)
    lote = por_id(Lote.objects.filter(sede__in=sedes).select_related('producto'), request.data.get('lote'))
    if lote is None:
        return Response(
            {'detalle': 'Revisa los campos marcados.', 'campos': {'lote': 'Elige un lote de tus sedes.'}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        movimiento = registrar_ajuste(lote=lote, usuario=request.user, datos=request.data)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    movimiento = MovimientoInventario.objects.select_related(
        'lote__producto', 'lote__sede', 'lote__proveedor', 'usuario', 'venta', 'merma',
        'fraccionamiento__lote_origen__producto', 'fraccionamiento__lote_resultante__producto',
    ).get(pk=movimiento.pk)
    return Response(fila(movimiento), status=status.HTTP_201_CREATED)
