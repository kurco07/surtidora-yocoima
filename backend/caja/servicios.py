"""Apertura y cierre de turnos de caja (HU12: arqueo multimoneda)."""

from collections import defaultdict
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import MetodoPago, TurnoCaja, TurnoCajaDetalle


def abrir_turno(caja, usuario, fondos=None):
    """Abre un turno. `fondos` es el efectivo inicial por moneda, ej.
    {'USD': 20, 'VES': 500}."""
    if not caja.activa:
        raise ValidationError('La caja está desactivada.')
    with transaction.atomic():
        turno = TurnoCaja(caja=caja, usuario=usuario)
        turno.full_clean()
        turno.save()
        for moneda, monto in (fondos or {}).items():
            TurnoCajaDetalle.objects.create(
                turno=turno, metodo_pago=MetodoPago.EFECTIVO, moneda=moneda, monto_apertura=monto
            )
    return turno


def montos_esperados(turno):
    """Lo que debería haber en caja por (método, moneda): fondo de apertura +
    cobros − vueltos de las ventas no canceladas del turno."""
    from ventas.models import Pago, Venta

    esperados = defaultdict(Decimal)
    for detalle in turno.detalles.all():
        esperados[(detalle.metodo_pago, detalle.moneda)] += detalle.monto_apertura
    pagos = Pago.objects.filter(venta__turno_caja=turno).exclude(venta__estado=Venta.Estado.CANCELADA)
    for pago in pagos:
        signo = 1 if pago.tipo == Pago.Tipo.COBRO else -1
        esperados[(pago.metodo_pago, pago.moneda)] += signo * pago.monto
    return dict(esperados)


def cerrar_turno(turno, conteos, observaciones=None):
    """Cierra el turno con lo contado físicamente o en el banco, por
    (método, moneda), ej. {('efectivo', 'USD'): 145, ('pago_movil', 'VES'): 3600}.
    Guarda lo esperado y lo contado; la diferencia se ve en cada detalle."""
    with transaction.atomic():
        turno = TurnoCaja.objects.select_for_update().get(pk=turno.pk)
        if turno.estado != TurnoCaja.Estado.ABIERTO:
            raise ValidationError('El turno ya está cerrado.')
        esperados = montos_esperados(turno)
        for metodo, moneda in set(esperados) | set(conteos):
            detalle, _ = TurnoCajaDetalle.objects.get_or_create(
                turno=turno, metodo_pago=metodo, moneda=moneda
            )
            detalle.monto_esperado = esperados.get((metodo, moneda), Decimal(0))
            detalle.monto_contado = Decimal(conteos.get((metodo, moneda), 0))
            detalle.save()
        turno.estado = TurnoCaja.Estado.CERRADO
        turno.fecha_cierre = timezone.now()
        turno.observaciones = observaciones
        turno.save()
    return turno
