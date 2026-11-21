"""Historial de cierres de caja en el panel (HU12).

El administrador y el gerente ven los turnos de sus sedes: los abiertos en
este momento (con lo esperado hasta ahora) y los cerrados con su arqueo."""

from collections import defaultdict
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from caja.models import TurnoCaja
from ventas.models import Venta
from .cierre import reporte
from .panel import PERIODOS, rango
from .permisos import datos_sedes, exigir_panel, sedes_visibles
from .views import dinero, error

TURNOS_VISIBLES = 100


def diferencias(turno):
    """{moneda: contado − esperado} sumando todos los métodos de pago."""
    totales = defaultdict(Decimal)
    for detalle in turno.detalles.all():
        if detalle.diferencia is not None:
            totales[detalle.moneda] += detalle.diferencia
    return totales


def fila(turno):
    cerrado = turno.estado == TurnoCaja.Estado.CERRADO
    totales = diferencias(turno) if cerrado else {}
    return {
        'id': str(turno.id),
        'caja': turno.caja.nombre,
        'sede': turno.caja.sede.nombre,
        'cajero': turno.usuario.nombre,
        'estado': turno.estado,
        'apertura': turno.fecha_apertura,
        'cierre': turno.fecha_cierre,
        'ventas': turno.num_ventas,
        'total': dinero(turno.total_ventas or 0),
        'diferencias': {moneda: dinero(monto) for moneda, monto in totales.items() if monto},
        'cuadra': cerrado and not any(totales.values()),
        'observaciones': turno.observaciones,
    }


@api_view(['GET'])
def cierres(request):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    periodo = request.query_params.get('periodo', 'semana')
    if periodo not in PERIODOS:
        return error('Período inválido.')
    sedes, sede, denegado = sedes_visibles(request)
    if denegado:
        return denegado

    (desde, hasta), _ = rango(periodo, timezone.localdate())
    validas = ~Q(ventas__estado=Venta.Estado.CANCELADA)
    turnos = list(
        TurnoCaja.objects.filter(caja__sede__in=sedes)
        # Los abiertos siempre se ven, aunque se hayan abierto antes del período.
        .filter(Q(fecha_apertura__gte=desde, fecha_apertura__lt=hasta) | Q(estado=TurnoCaja.Estado.ABIERTO))
        .select_related('caja__sede', 'usuario')
        .prefetch_related('detalles')
        .annotate(num_ventas=Count('ventas', filter=validas), total_ventas=Sum('ventas__total', filter=validas))
        .order_by('-fecha_apertura')[:TURNOS_VISIBLES]
    )
    filas = [fila(t) for t in turnos]
    cerrados = [f for f in filas if f['estado'] == TurnoCaja.Estado.CERRADO]
    return Response(
        {
            'sedes': datos_sedes(request.user.sedes_permitidas().filter(activa=True)),
            'sede': str(sede.id) if sede else None,
            'periodo': periodo,
            'estadisticas': {
                'abiertos': len(filas) - len(cerrados),
                'cerrados': len(cerrados),
                'con_diferencias': sum(1 for f in cerrados if not f['cuadra']),
                'vendido': dinero(sum((Decimal(f['total']) for f in filas), Decimal(0))),
            },
            'turnos': filas,
        }
    )


@api_view(['GET'])
def cierre(request, pk):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    sedes = request.user.sedes_permitidas().filter(activa=True)
    try:
        turno = (
            TurnoCaja.objects.select_related('caja__sede', 'usuario').filter(pk=pk, caja__sede__in=sedes).first()
        )
    except ValidationError:
        turno = None
    if turno is None:
        return error('Ese turno no existe o no es de tus sedes.', status.HTTP_404_NOT_FOUND)

    ventas = (
        Venta.objects.filter(turno_caja=turno)
        .select_related('cliente')
        .prefetch_related('pagos')
        .order_by('fecha')
    )
    return Response(
        {
            **reporte(turno),
            'detalle_ventas': [
                {
                    'id': str(v.id),
                    'numero': v.numero,
                    'fecha': v.fecha,
                    'cliente': v.cliente.nombre if v.cliente else None,
                    'estado': v.estado,
                    'total': dinero(v.total),
                    'pagos': [
                        {
                            'tipo': p.tipo,
                            'metodo': p.get_metodo_pago_display(),
                            'moneda': p.moneda,
                            'monto': dinero(p.monto),
                        }
                        for p in v.pagos.all()
                    ],
                }
                for v in ventas
            ],
        }
    )
