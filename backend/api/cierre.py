"""Cierre de turno y arqueo multimoneda en el POS (HU12).

GET muestra lo que debería haber en caja por método de pago y moneda; POST
recibe lo contado, cierra el turno y devuelve el reporte con las diferencias."""

from collections import defaultdict
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db.models import Count, Sum
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from caja.models import MetodoPago, TurnoCaja
from caja.servicios import cerrar_turno, montos_esperados
from tenants.models import Moneda
from ventas.models import Pago, Venta
from .views import datos_tasa, dinero, error, exigir_pos, mensaje_de, turno_de

# Efectivo primero (es lo que se cuenta a mano), luego el resto como en el cobro.
ORDEN_METODOS = list(MetodoPago.values)
ORDEN_MONEDAS = ['USD', 'VES']


def clave(metodo, moneda):
    return f'{metodo}:{moneda}'


def reporte(turno):
    """Resumen del turno. Abierto: esperado al momento. Cerrado: esperado y
    contado guardados al cerrar."""
    ventas = Venta.objects.filter(turno_caja=turno).exclude(estado=Venta.Estado.CANCELADA)
    resumen_ventas = ventas.aggregate(cantidad=Count('id'), total=Sum('total'))

    movimientos = defaultdict(lambda: {'cobros': Decimal(0), 'vueltos': Decimal(0)})
    cobrado_usd = Decimal(0)
    for pago in Pago.objects.filter(venta__in=ventas):
        fila = movimientos[(pago.metodo_pago, pago.moneda)]
        if pago.tipo == Pago.Tipo.COBRO:
            fila['cobros'] += pago.monto
            cobrado_usd += pago.monto_usd or 0
        else:
            fila['vueltos'] += pago.monto
            cobrado_usd -= pago.monto_usd or 0

    detalles = {(d.metodo_pago, d.moneda): d for d in turno.detalles.all()}
    cerrado = turno.estado == TurnoCaja.Estado.CERRADO
    esperados = (
        {k: d.monto_esperado or Decimal(0) for k, d in detalles.items()} if cerrado else montos_esperados(turno)
    )
    claves = set(esperados) | set(movimientos) | set(detalles)
    claves = sorted(claves, key=lambda k: (ORDEN_METODOS.index(k[0]), ORDEN_MONEDAS.index(k[1])))

    lineas = []
    for metodo, moneda in claves:
        detalle = detalles.get((metodo, moneda))
        contado = detalle.monto_contado if detalle and cerrado else None
        esperado = esperados.get((metodo, moneda), Decimal(0))
        lineas.append(
            {
                'clave': clave(metodo, moneda),
                'metodo_pago': metodo,
                'metodo': MetodoPago(metodo).label,
                'moneda': moneda,
                'apertura': dinero(detalle.monto_apertura if detalle else 0),
                'cobros': dinero(movimientos[(metodo, moneda)]['cobros']),
                'vueltos': dinero(movimientos[(metodo, moneda)]['vueltos']),
                'esperado': dinero(esperado),
                'contado': dinero(contado),
                'diferencia': dinero(contado - esperado) if contado is not None else None,
            }
        )

    return {
        'turno': {
            'id': str(turno.id),
            'estado': turno.estado,
            'caja': turno.caja.nombre,
            'sede': turno.caja.sede.nombre,
            'cajero': turno.usuario.nombre,
            'apertura': turno.fecha_apertura,
            'cierre': turno.fecha_cierre,
            'observaciones': turno.observaciones,
        },
        # La tasa de hoy solo tiene sentido mientras el turno sigue abierto.
        'tasa': None if cerrado else datos_tasa(turno.caja.sede),
        'ventas': {
            'cantidad': resumen_ventas['cantidad'],
            'total': dinero(resumen_ventas['total'] or 0),
            'cobrado_usd': dinero(cobrado_usd),
        },
        'lineas': lineas,
    }


def leer_conteos(datos, esperadas):
    """{(método, moneda): monto} desde [{metodo_pago, moneda, monto}]. Toda
    línea que el sistema espera debe venir contada."""
    conteos, campos = {}, {}
    for fila in datos.get('conteos') or []:
        metodo, moneda = fila.get('metodo_pago'), fila.get('moneda')
        if metodo not in MetodoPago.values or moneda not in Moneda.values:
            return None, {'conteos': 'Método de pago o moneda inválidos.'}
        try:
            monto = Decimal(str(fila.get('monto')))
        except InvalidOperation:
            monto = None
        if monto is None or not monto.is_finite() or monto < 0:
            campos[clave(metodo, moneda)] = 'Escribe un monto válido (0 o más).'
            continue
        conteos[(metodo, moneda)] = monto.quantize(Decimal('0.01'))
    for metodo, moneda in esperadas:
        if (metodo, moneda) not in conteos and clave(metodo, moneda) not in campos:
            campos[clave(metodo, moneda)] = 'Falta el monto contado.'
    return conteos, campos


@api_view(['GET', 'POST'])
def pos_cierre(request):
    denegado = exigir_pos(request.user)
    if denegado:
        return denegado
    turno = turno_de(request.user)
    if turno is None:
        return error('No tienes un turno de caja abierto.', status.HTTP_409_CONFLICT)
    if request.method == 'GET':
        return Response(reporte(turno))

    esperadas = [(l['metodo_pago'], l['moneda']) for l in reporte(turno)['lineas']]
    conteos, campos = leer_conteos(request.data, esperadas)
    if campos:
        return Response(
            {'detalle': 'Revisa los montos contados.', 'campos': campos}, status=status.HTTP_400_BAD_REQUEST
        )
    try:
        turno = cerrar_turno(turno, conteos, observaciones=(request.data.get('observaciones') or '').strip() or None)
    except ValidationError as exc:
        return error(mensaje_de(exc))
    turno = TurnoCaja.objects.select_related('caja__sede', 'usuario').get(pk=turno.pk)
    return Response(reporte(turno))
