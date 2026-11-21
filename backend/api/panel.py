"""API del panel (administrador y gerente de sede). Primera pantalla: el
inicio (maqueta interfaces/mockup-admin-home.html). Todo se limita a las
sedes del usuario, o a una sola si elige ?sede=."""

from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from catalogo.models import ProductoSede
from inventario.models import Lote
from ventas.models import DetalleVenta, Venta

from .permisos import datos_sedes, exigir_panel, sedes_visibles
from .views import datos_usuario, dinero, error, numero

PERIODOS = ('hoy', 'semana', 'mes')
DIAS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
DIAS_ALERTA_VENCIMIENTO = 30


def inicio_del_dia(dia):
    return timezone.make_aware(datetime.combine(dia, time.min))


def rango(periodo, hoy):
    """(desde, hasta) del período y del período anterior de igual largo."""
    if periodo == 'hoy':
        desde = hoy
    elif periodo == 'semana':
        desde = hoy - timedelta(days=6)
    else:
        desde = hoy.replace(day=1)
    hasta = hoy + timedelta(days=1)
    largo = hasta - desde
    return (inicio_del_dia(desde), inicio_del_dia(hasta)), (inicio_del_dia(desde - largo), inicio_del_dia(desde))


def ventas_validas(sedes):
    """Lo que cuenta como venta: sin las canceladas ni los pedidos online
    cuyo pago aún no se aprobó (pendientes)."""
    return (
        Venta.objects.filter(sede__in=sedes)
        .exclude(estado=Venta.Estado.CANCELADA)
        .exclude(canal=Venta.Canal.ECOMMERCE, estado=Venta.Estado.PENDIENTE)
    )


def resumen_ventas(sedes, desde, hasta):
    datos = ventas_validas(sedes).filter(fecha__gte=desde, fecha__lt=hasta).aggregate(
        total=Sum('total'), cantidad=Count('id')
    )
    total = datos['total'] or Decimal(0)
    cantidad = datos['cantidad']
    return {'total': total, 'cantidad': cantidad, 'ticket': total / cantidad if cantidad else Decimal(0)}


def variacion(actual, anterior):
    """Cambio porcentual redondeado; None si no hay base para comparar."""
    if not anterior:
        return None
    return round(float((actual - anterior) / anterior * 100))


def bajo_stock(sedes):
    """Productos (por sede) con stock por debajo de su mínimo, en esas sedes."""
    stock = defaultdict(Decimal)
    for fila in Lote.objects.filter(sede__in=sedes).values('producto', 'sede').annotate(total=Sum('cantidad_actual')):
        stock[(fila['producto'], fila['sede'])] = fila['total']
    alertas = []
    asignaciones = ProductoSede.objects.filter(sede__in=sedes, disponible=True, producto__activo=True)
    for asignacion in asignaciones.select_related(
        'producto', 'sede'
    ):
        actual = stock[(asignacion.producto_id, asignacion.sede_id)]
        minimo = asignacion.stock_minimo_efectivo
        if minimo and actual < minimo:
            alertas.append(
                {
                    'producto_id': str(asignacion.producto_id),
                    'producto': asignacion.producto.nombre,
                    'sede': asignacion.sede.nombre,
                    'stock': numero(actual),
                    'minimo': numero(minimo),
                    'unidad': asignacion.producto.unidad_medida
                    if asignacion.producto.tipo_venta == 'fraccionado'
                    else 'uds',
                    # Qué tan vacío está, para ordenar: 0 = agotado.
                    'nivel': float(actual / minimo),
                }
            )
    return sorted(alertas, key=lambda a: a['nivel'])


def lotes_por_vencer(sedes, hoy):
    lotes = (
        Lote.objects.filter(
            sede__in=sedes,
            cantidad_actual__gt=0,
            fecha_vencimiento__isnull=False,
            fecha_vencimiento__lte=hoy + timedelta(days=DIAS_ALERTA_VENCIMIENTO),
        )
        .select_related('producto', 'sede')
        .order_by('fecha_vencimiento')
    )
    return [
        {
            'producto': lote.producto.nombre,
            'lote': lote.numero_lote,
            'sede': lote.sede.nombre,
            'dias': (lote.fecha_vencimiento - hoy).days,
        }
        for lote in lotes
    ]


@api_view(['GET'])
def inicio(request):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    periodo = request.query_params.get('periodo', 'hoy')
    if periodo not in PERIODOS:
        return error('Período inválido.')
    sedes, sede, denegado = sedes_visibles(request)
    if denegado:
        return denegado

    hoy = timezone.localdate()
    (desde, hasta), (antes_desde, antes_hasta) = rango(periodo, hoy)
    actual = resumen_ventas(sedes, desde, hasta)
    anterior = resumen_ventas(sedes, antes_desde, antes_hasta)

    # Ventas de los últimos 7 días (el gráfico no depende del período),
    # agrupadas por día en la zona horaria de la tienda.
    totales_por_dia = defaultdict(Decimal)
    for venta in ventas_validas(sedes).filter(fecha__gte=inicio_del_dia(hoy - timedelta(days=6))).only('fecha', 'total'):
        totales_por_dia[timezone.localdate(venta.fecha)] += venta.total
    semana = [
        {
            'fecha': dia.isoformat(),
            'dia': DIAS[dia.weekday()],
            'total': dinero(totales_por_dia[dia]),
            'hoy': dia == hoy,
        }
        for dia in (hoy - timedelta(days=n) for n in range(6, -1, -1))
    ]

    # Los pedidos recientes sí muestran los online pendientes (por aprobar).
    recientes = (
        Venta.objects.filter(sede__in=sedes)
        .exclude(estado=Venta.Estado.CANCELADA)
        .select_related('cliente', 'tipo_cliente', 'sede')
        .annotate(items=Count('detalles'))
        .order_by('-fecha')[:5]
    )
    mas_vendidos = (
        DetalleVenta.objects.filter(
            venta__in=ventas_validas(sedes), venta__fecha__gte=desde, venta__fecha__lt=hasta
        )
        .values('producto__nombre', 'producto__tipo_venta', 'producto__unidad_medida')
        .annotate(cantidad=Sum('cantidad'), ingreso=Sum('subtotal'))
        .order_by('-ingreso')[:4]
    )
    alertas = bajo_stock(sedes)

    return Response(
        {
            'usuario': datos_usuario(request.user),
            # Sedes para el selector: todas las del usuario, y la elegida (o null = todas).
            'sedes': datos_sedes(request.user.sedes_permitidas().filter(activa=True)),
            'sede': str(sede.id) if sede else None,
            'periodo': periodo,
            'hoy': hoy.isoformat(),
            'estadisticas': {
                'ventas': dinero(actual['total']),
                'ventas_variacion': variacion(actual['total'], anterior['total']),
                'pedidos': actual['cantidad'],
                'pedidos_variacion': variacion(actual['cantidad'], anterior['cantidad']),
                'ticket': dinero(actual['ticket']),
                'ticket_variacion': variacion(actual['ticket'], anterior['ticket']),
                'bajo_stock': len(alertas),
            },
            'semana': semana,
            'recientes': [
                {
                    'id': str(v.id),
                    'numero': v.numero,
                    'sede': v.sede.nombre,
                    'cliente': v.cliente.nombre if v.cliente else None,
                    'tipo_cliente': v.tipo_cliente.nombre,
                    'canal': v.canal,
                    'tipo_entrega': v.tipo_entrega,
                    'items': v.items,
                    'estado': v.estado,
                    'estado_texto': v.get_estado_display(),
                    'total': dinero(v.total),
                    'fecha': v.fecha,
                }
                for v in recientes
            ],
            'mas_vendidos': [
                {
                    'producto': fila['producto__nombre'],
                    'cantidad': numero(fila['cantidad']),
                    'unidad': fila['producto__unidad_medida']
                    if fila['producto__tipo_venta'] == 'fraccionado'
                    else 'uds',
                    'ingreso': dinero(fila['ingreso']),
                }
                for fila in mas_vendidos
            ],
            'bajo_stock': alertas[:5],
            'lotes_por_vencer': lotes_por_vencer(sedes, hoy)[:5],
        }
    )
