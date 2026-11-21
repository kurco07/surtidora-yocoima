"""Registro de ventas de mostrador (HU5, HU7, HU9)."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from caja.models import TasaCambio, TurnoCaja
from catalogo.models import ProductoSede, TipoCliente, TipoVenta
from inventario.models import Lote, MovimientoInventario, TipoMovimiento
from tenants.models import Moneda

from .models import CENTAVO, DetalleVenta, Pago, Venta, redondear


def calcular_vuelto(total_usd, cobros, tasa=None):
    """Cuánto falta o cuánto vuelto dar, dados los cobros
    [(moneda, monto), ...]. El vuelto se informa en USD y en bolívares."""
    pagado = Decimal(0)
    for moneda, monto in cobros:
        if moneda == Moneda.USD:
            pagado += Decimal(monto)
        else:
            if not tasa:
                raise ValidationError('No hay tasa de cambio registrada para convertir los bolívares.')
            pagado += Decimal(monto) / Decimal(tasa)
    diferencia = redondear(pagado) - redondear(total_usd)
    return {
        'pagado_usd': redondear(pagado),
        'faltante_usd': max(-diferencia, Decimal(0)),
        'vuelto_usd': max(diferencia, Decimal(0)),
        'vuelto_ves': redondear(max(diferencia, Decimal(0)) * Decimal(tasa)) if tasa else None,
    }


def _precio_en_usd(producto, tipo_cliente, sede, tasa):
    precio = producto.precio_vigente(tipo_cliente, sede)
    if precio is None:
        raise ValidationError(f'"{producto}" no tiene precio {tipo_cliente} vigente en {sede}.')
    if precio.moneda == Moneda.USD:
        return precio.precio
    if tasa is None:
        raise ValidationError(f'"{producto}" tiene precio en bolívares y no hay tasa de cambio registrada.')
    return redondear(precio.precio / tasa.tasa)


def cotizar(lineas, sede, cliente=None):
    """Total en USD de unas líneas [(producto, cantidad), ...] con los
    precios vigentes de la sede, sin guardar nada (para mostrarlo en el POS
    antes de cobrar)."""
    tipo_cliente = cliente.tipo_cliente if cliente else TipoCliente.objects.get(nombre=TipoCliente.DETAL)
    tasa = TasaCambio.vigente(sede)
    return sum(
        (redondear(Decimal(str(cantidad)) * _precio_en_usd(producto, tipo_cliente, sede, tasa)) for producto, cantidad in lineas),
        Decimal(0),
    )


def _descontar_fefo(venta, producto, cantidad, precio_unitario, usuario):
    """Saca la cantidad de los lotes de la sede que vencen antes (FEFO) y
    deja una línea de venta y un movimiento de inventario por lote."""
    lotes = (
        Lote.objects.select_for_update()
        .filter(producto=producto, sede=venta.sede, cantidad_actual__gt=0)
        .order_by(F('fecha_vencimiento').asc(nulls_last=True), 'fecha_ingreso')
    )
    restante = cantidad
    for lote in lotes:
        tomar = min(restante, lote.cantidad_actual)
        DetalleVenta.objects.create(
            venta=venta, producto=producto, lote=lote, cantidad=tomar, precio_unitario=precio_unitario
        )
        lote.cantidad_actual -= tomar
        lote.save(update_fields=['cantidad_actual'])
        MovimientoInventario.objects.create(
            lote=lote, usuario=usuario, venta=venta, tipo_movimiento=TipoMovimiento.VENTA, cantidad=-tomar
        )
        restante -= tomar
        if restante == 0:
            return
    disponible = cantidad - restante
    raise ValidationError(
        f'Stock insuficiente de "{producto}" en {venta.sede}: hay {disponible.normalize()}, '
        f'se piden {cantidad.normalize()}.'
    )


def registrar_venta_mostrador(*, turno, usuario, lineas, pagos, cliente=None, observaciones=None):
    """Registra una venta de mostrador completa y la deja en estado `completada`.

    - lineas: [(producto, cantidad), ...]. El precio sale de la lista vigente
      de la sede según el tipo del cliente (sin cliente: Detal). Los precios
      de mayorista solo se aplican a clientes registrados como mayoristas.
    - pagos: [{'metodo_pago': 'efectivo', 'moneda': 'USD', 'monto': 10,
      'tipo': 'cobro' | 'vuelto', 'referencia': ...}, ...]. Lo cobrado menos
      el vuelto debe cubrir exactamente el total (ver `calcular_vuelto`).

    Si algo falla (sin stock, sin precio, pagos que no cuadran), no se guarda
    nada: ni la venta ni los descuentos de inventario.
    """
    with transaction.atomic():
        turno = TurnoCaja.objects.select_for_update().select_related('caja__sede').get(pk=turno.pk)
        if turno.estado != TurnoCaja.Estado.ABIERTO:
            raise ValidationError('El turno de caja está cerrado.')
        if turno.usuario_id != usuario.id:
            raise ValidationError('Ese turno de caja es de otro cajero.')
        if not lineas:
            raise ValidationError('La venta no tiene productos.')

        sede = turno.caja.sede
        tipo_cliente = cliente.tipo_cliente if cliente else TipoCliente.objects.get(nombre=TipoCliente.DETAL)
        tasa = TasaCambio.vigente(sede)
        venta = Venta.objects.create(
            sede=sede,
            canal=Venta.Canal.MOSTRADOR,
            estado=Venta.Estado.COMPLETADA,
            cliente=cliente,
            tipo_cliente=tipo_cliente,
            usuario=usuario,
            turno_caja=turno,
            tasa_cambio_aplicada=tasa.tasa if tasa else None,
            observaciones=observaciones,
        )

        for producto, cantidad in lineas:
            cantidad = Decimal(str(cantidad))
            if cantidad <= 0:
                raise ValidationError(f'La cantidad de "{producto}" debe ser mayor que cero.')
            if producto.tipo_venta == TipoVenta.UNIDAD and cantidad != cantidad.to_integral_value():
                raise ValidationError(f'"{producto}" se vende por unidad: la cantidad debe ser entera.')
            if not ProductoSede.objects.filter(producto=producto, sede=sede, disponible=True).exists():
                raise ValidationError(f'"{producto}" no está disponible en {sede}.')
            precio = _precio_en_usd(producto, tipo_cliente, sede, tasa)
            _descontar_fefo(venta, producto, cantidad, precio, usuario)

        venta.subtotal = venta.total = sum((d.subtotal for d in venta.detalles.all()), Decimal(0))
        venta.save(update_fields=['subtotal', 'total'])

        registrar_pagos(venta, pagos, tasa, usuario)
    return venta


def registrar_pagos(venta, pagos, tasa, usuario):
    """Guarda los pagos (cobros y vueltos) de una venta cobrada en caja y
    comprueba que cubran exactamente el total (tolerancia de un centavo por
    el redondeo al convertir bolívares). Debe llamarse dentro de una
    transacción: si no cuadra, lanza ValidationError y no queda nada."""
    for datos in pagos:
        moneda = datos['moneda']
        if moneda != Moneda.USD and tasa is None:
            raise ValidationError(f'No hay tasa de cambio registrada en {venta.sede} para cobrar en bolívares.')
        Pago.objects.create(
            venta=venta,
            tipo=datos.get('tipo', Pago.Tipo.COBRO),
            metodo_pago=datos['metodo_pago'],
            moneda=moneda,
            monto=datos['monto'],
            tasa_cambio_aplicada=None if moneda == Moneda.USD else tasa.tasa,
            referencia=datos.get('referencia'),
            validado=True,
            validado_por=usuario,
        )
    diferencia = venta.total_pagado() - venta.total
    if diferencia < -CENTAVO:
        raise ValidationError(f'Faltan {-diferencia} USD por cobrar.')
    if diferencia > CENTAVO:
        raise ValidationError(f'Se cobró {diferencia} USD de más: registra el vuelto.')
