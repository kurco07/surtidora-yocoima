"""Reportes y analítica del panel (maqueta mockup-admin-reportes.html, HU13).

Ventas, pedidos, ticket promedio y la ganancia bruta real: cada línea de
venta sabe de qué lote salió, así que su costo es cantidad × costo del lote.
Todo limitado a las sedes del usuario (o a una, con ?sede=)."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.db.models.functions import ExtractHour, TruncDate
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from ventas.models import DetalleVenta, Venta
from .panel import inicio_del_dia, ventas_validas
from .permisos import datos_sedes, exigir_panel, sedes_visibles
from .views import dinero, error, numero

PERIODOS = ('semana', 'mes', 'personalizado')
MAXIMO_DIAS = 366
# Franjas de 2 horas para "Horas pico".
HORAS_FRANJA = 2
MAS_VENDIDOS = 10

COSTO = ExpressionWrapper(F('cantidad') * F('lote__costo_unitario'), output_field=DecimalField(max_digits=18, decimal_places=4))


def rango(request, hoy):
    """(desde, hasta) como fechas, ambas incluidas, o un mensaje de error."""
    periodo = request.query_params.get('periodo', 'mes')
    if periodo not in PERIODOS:
        return None, None, 'Período inválido.'
    if periodo == 'semana':
        return hoy - timedelta(days=6), hoy, None
    if periodo == 'mes':
        return hoy.replace(day=1), hoy, None
    try:
        desde = date.fromisoformat(request.query_params.get('desde', ''))
        hasta = date.fromisoformat(request.query_params.get('hasta', ''))
    except ValueError:
        return None, None, 'Elige las fechas desde y hasta.'
    if desde > hasta:
        return None, None, 'La fecha "desde" debe ser anterior a "hasta".'
    if (hasta - desde).days >= MAXIMO_DIAS:
        return None, None, 'El rango puede ser de un año como máximo.'
    return desde, hasta, None


def porcentaje(parte, total):
    return round(float(parte / total * 100), 1) if total else 0


def margen(ingreso, costo):
    return {'ganancia': dinero(ingreso - costo), 'margen': porcentaje(ingreso - costo, ingreso)}


def grupos(desde, hasta):
    """Barras del gráfico: por día hasta 2 semanas; si no, por semanas desde
    `desde`; con más de 13 semanas, por mes. [(etiqueta, inicio, fin)]."""
    dias = (hasta - desde).days + 1
    if dias <= 14:
        return [(f'{d:%d/%m}', d, d) for d in (desde + timedelta(days=n) for n in range(dias))]
    if dias <= 13 * 7:
        semanas = []
        inicio = desde
        while inicio <= hasta:
            fin = min(inicio + timedelta(days=6), hasta)
            semanas.append((f'Sem {len(semanas) + 1}', inicio, fin))
            inicio = fin + timedelta(days=1)
        return semanas
    meses = []
    inicio = desde
    while inicio <= hasta:
        siguiente = (inicio.replace(day=1) + timedelta(days=32)).replace(day=1)
        fin = min(siguiente - timedelta(days=1), hasta)
        meses.append((f'{inicio:%m/%Y}', inicio, fin))
        inicio = siguiente
    return meses


def nivel(valor, maximo):
    proporcion = valor / maximo if maximo else 0
    if proporcion >= 0.8:
        return 'Muy alto'
    if proporcion >= 0.5:
        return 'Alto'
    if proporcion >= 0.25:
        return 'Medio'
    return 'Bajo'


@api_view(['GET'])
def reportes(request):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    sedes, sede, denegado = sedes_visibles(request)
    if denegado:
        return denegado
    hoy = timezone.localdate()
    desde, hasta, mensaje = rango(request, hoy)
    if mensaje:
        return error(mensaje)

    ventas = (
        ventas_validas(sedes)
        .filter(fecha__gte=inicio_del_dia(desde), fecha__lt=inicio_del_dia(hasta + timedelta(days=1)))
    )
    detalles = DetalleVenta.objects.filter(venta__in=ventas)

    resumen = ventas.aggregate(total=Sum('total'), cantidad=Count('id'))
    total = resumen['total'] or Decimal(0)
    cantidad = resumen['cantidad']
    costo_total = detalles.aggregate(costo=Sum(COSTO))['costo'] or Decimal(0)

    # Ventas por día (en la hora de la tienda) y agrupadas para el gráfico.
    por_dia = dict(ventas.annotate(dia=TruncDate('fecha')).values_list('dia').annotate(t=Sum('total')))
    barras = [
        {
            'etiqueta': etiqueta,
            'desde': inicio,
            'hasta': fin,
            'total': dinero(
                sum((por_dia.get(inicio + timedelta(days=n), 0) for n in range((fin - inicio).days + 1)), Decimal(0))
            ),
            'actual': inicio <= hoy <= fin,
        }
        for etiqueta, inicio, fin in grupos(desde, hasta)
    ]

    franjas = defaultdict(int)
    for hora, pedidos in ventas.annotate(hora=ExtractHour('fecha')).values_list('hora').annotate(n=Count('id')):
        franjas[hora - hora % HORAS_FRANJA] += pedidos
    mayor = max(franjas.values(), default=0)
    horas = [
        {
            'franja': f'{inicio:02d}:00 – {inicio + HORAS_FRANJA:02d}:00',
            'pedidos': pedidos,
            'proporcion': porcentaje(pedidos, mayor),
            'nivel': nivel(pedidos, mayor),
        }
        for inicio, pedidos in sorted(franjas.items(), key=lambda f: -f[1])
    ]

    canales = {fila['canal']: fila for fila in ventas.values('canal').annotate(t=Sum('total'), n=Count('id'))}
    por_canal = [
        {
            'canal': canal,
            'nombre': nombre,
            'total': dinero(canales.get(canal, {}).get('t') or 0),
            'pedidos': canales.get(canal, {}).get('n') or 0,
            'porcentaje': porcentaje(canales.get(canal, {}).get('t') or 0, total),
        }
        for canal, nombre in [(Venta.Canal.ECOMMERCE, 'Tienda online'), (Venta.Canal.MOSTRADOR, 'Mostrador')]
    ]

    # Categoría principal: la padre si es subcategoría.
    categorias = defaultdict(lambda: {'ingreso': Decimal(0), 'costo': Decimal(0)})
    filas_categoria = detalles.values(
        'producto__categoria__nombre', 'producto__categoria__categoria_padre__nombre'
    ).annotate(ingreso=Sum('subtotal'), costo=Sum(COSTO))
    for fila in filas_categoria:
        nombre = fila['producto__categoria__categoria_padre__nombre'] or fila['producto__categoria__nombre']
        categorias[nombre]['ingreso'] += fila['ingreso'] or 0
        categorias[nombre]['costo'] += fila['costo'] or 0
    ingreso_lineas = sum((c['ingreso'] for c in categorias.values()), Decimal(0))
    por_categoria = sorted(
        (
            {
                'nombre': nombre,
                'total': dinero(c['ingreso']),
                'porcentaje': porcentaje(c['ingreso'], ingreso_lineas),
                **margen(c['ingreso'], c['costo']),
            }
            for nombre, c in categorias.items()
        ),
        key=lambda c: -Decimal(c['total']),
    )

    productos = (
        detalles.values('producto__nombre', 'producto__tipo_venta', 'producto__unidad_medida')
        .annotate(vendido=Sum('cantidad'), ingreso=Sum('subtotal'), costo=Sum(COSTO))
        .order_by('-ingreso')[:MAS_VENDIDOS]
    )
    mas_vendidos = [
        {
            'producto': p['producto__nombre'],
            'cantidad': numero(p['vendido']),
            'unidad': p['producto__unidad_medida'] if p['producto__tipo_venta'] == 'fraccionado' else 'uds',
            'total': dinero(p['ingreso']),
            **margen(p['ingreso'], p['costo'] or 0),
        }
        for p in productos
    ]

    por_sede = [
        {
            'sede': fila['sede__nombre'],
            'total': dinero(fila['t']),
            'pedidos': fila['n'],
            'ticket': dinero(fila['t'] / fila['n']),
            'porcentaje': porcentaje(fila['t'], total),
        }
        for fila in ventas.values('sede__nombre').annotate(t=Sum('total'), n=Count('id')).order_by('-t')
    ]

    return Response(
        {
            'sedes': datos_sedes(request.user.sedes_permitidas().filter(activa=True)),
            'sede': str(sede.id) if sede else None,
            'periodo': request.query_params.get('periodo', 'mes'),
            'desde': desde,
            'hasta': hasta,
            'estadisticas': {
                'ventas': dinero(total),
                'pedidos': cantidad,
                'ticket': dinero(total / cantidad if cantidad else 0),
                'costo': dinero(costo_total),
                **margen(total, costo_total),
            },
            'barras': barras,
            'horas': horas,
            'canales': por_canal,
            'categorias': por_categoria,
            'mas_vendidos': mas_vendidos,
            'por_sede': por_sede,
        }
    )
