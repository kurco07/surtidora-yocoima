"""Carrito y pedidos de la tienda online (HU15, HU16).

El pedido se guarda como una `venta` de canal ecommerce en estado
`pendiente`, sin turno de caja ni cajero, con sus líneas SIN lote: el stock
no se descuenta hasta que el encargado de despacho aprueba el pago (Parte 3).
Al crear solo se comprueba que haya disponibilidad."""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum

from caja.models import MetodoPago, TasaCambio
from catalogo.models import ProductoSede, TipoVenta
from inventario.models import Lote
from tenants.models import ConfiguracionTienda, Moneda

from .models import Carrito, DetalleCarrito, DetalleVenta, Pago, Venta, redondear

# Métodos que se pagan antes (con comprobante) y en qué moneda se paga cada uno.
MONEDA_METODO = {
    MetodoPago.PAGO_MOVIL: Moneda.VES,
    MetodoPago.TRANSFERENCIA: Moneda.VES,
    MetodoPago.ZELLE: Moneda.USD,
}


def configuracion():
    return ConfiguracionTienda.actual()


def metodos_disponibles(config, tipo_entrega=None):
    """[(método, datos para pagar)] que ofrece la tienda. El efectivo solo al
    retirar en tienda (se cobra en la caja)."""
    metodos = [
        (metodo, getattr(config, metodo))
        for metodo in (MetodoPago.PAGO_MOVIL, MetodoPago.TRANSFERENCIA, MetodoPago.ZELLE)
        if (getattr(config, metodo) or '').strip()
    ]
    if config.efectivo_al_retirar and tipo_entrega != Venta.TipoEntrega.DELIVERY:
        metodos.append((MetodoPago.EFECTIVO, 'Pagas en efectivo (USD o Bs) en la caja al retirar tu pedido.'))
    return metodos


def leer_cantidad(producto, valor):
    try:
        cantidad = Decimal(str(valor))
    except InvalidOperation:
        raise ValidationError({'cantidad': 'Debe ser un número.'})
    if not cantidad.is_finite() or cantidad <= 0:
        raise ValidationError({'cantidad': 'Debe ser mayor que cero.'})
    if producto.tipo_venta == TipoVenta.UNIDAD and cantidad != cantidad.to_integral_value():
        raise ValidationError({'cantidad': f'"{producto}" se vende por unidad: la cantidad debe ser entera.'})
    if cantidad != cantidad.quantize(Decimal('0.001')):
        raise ValidationError({'cantidad': 'Usa como máximo 3 decimales.'})
    return cantidad


def carrito_de(cliente):
    return Carrito.objects.get_or_create(cliente=cliente)[0]


def poner_en_carrito(cliente, producto, cantidad, sumar=True):
    """Agrega (o suma) un producto al carrito; con sumar=False fija la cantidad."""
    cantidad = leer_cantidad(producto, cantidad)
    carrito = carrito_de(cliente)
    with transaction.atomic():
        linea = DetalleCarrito.objects.select_for_update().filter(carrito=carrito, producto=producto).first()
        if linea is None:
            linea = DetalleCarrito.objects.create(carrito=carrito, producto=producto, cantidad=cantidad)
        else:
            linea.cantidad = linea.cantidad + cantidad if sumar else cantidad
            linea.save(update_fields=['cantidad'])
        carrito.save(update_fields=['fecha_actualizacion'])
    return linea


def quitar_de_carrito(cliente, producto):
    DetalleCarrito.objects.filter(carrito__cliente=cliente, producto=producto).delete()


def _precio(producto, tipo_cliente, sede, tasa):
    precio = producto.precio_vigente(tipo_cliente, sede)
    if precio is None:
        return None
    if precio.moneda == Moneda.USD:
        return precio.precio
    return redondear(precio.precio / tasa.tasa) if tasa else None


def resumen_carrito(cliente, sede):
    """Las líneas del carrito con el precio y la disponibilidad de hoy en esa
    sede. Cada línea trae `problema` si no se puede pedir así."""
    tasa = TasaCambio.vigente(sede)
    detalles = list(
        DetalleCarrito.objects.filter(carrito__cliente=cliente).select_related('producto').order_by('fecha_agregado')
    )
    productos = [d.producto for d in detalles]
    disponibles = set(
        ProductoSede.objects.filter(producto__in=productos, sede=sede, disponible=True).values_list(
            'producto', flat=True
        )
    )
    stock = dict(
        Lote.objects.filter(producto__in=productos, sede=sede)
        .values_list('producto')
        .annotate(total=Sum('cantidad_actual'))
    )
    lineas = []
    for detalle in detalles:
        producto = detalle.producto
        precio = _precio(producto, cliente.tipo_cliente, sede, tasa)
        hay = stock.get(producto.id) or Decimal(0)
        problema = None
        if not producto.activo or producto.id not in disponibles:
            problema = 'No se vende en esta sede.'
        elif precio is None:
            problema = f'No tiene precio {cliente.tipo_cliente} en esta sede.'
        elif hay < detalle.cantidad:
            problema = f'Solo quedan {hay.normalize():f}.' if hay > 0 else 'Agotado.'
        lineas.append(
            {
                'detalle': detalle,
                'producto': producto,
                'cantidad': detalle.cantidad,
                'precio': precio,
                'subtotal': redondear(detalle.cantidad * precio) if precio is not None else None,
                'stock': hay,
                'problema': problema,
            }
        )
    subtotal = sum((l['subtotal'] for l in lineas if l['subtotal'] is not None and not l['problema']), Decimal(0))
    return {'tasa': tasa, 'lineas': lineas, 'subtotal': subtotal}


def crear_pedido(*, cliente, sede, datos, comprobante=None):
    """Convierte el carrito en un pedido `pendiente` (pago por verificar).

    datos: tipo_entrega ('retiro_tienda' | 'delivery'), direccion (id, si es
    delivery), metodo_pago, referencia, observaciones. `comprobante` es la
    ruta del archivo ya guardado (obligatorio salvo efectivo al retirar)."""
    config = configuracion()
    errores = {}
    tipo_entrega = datos.get('tipo_entrega')
    if tipo_entrega not in Venta.TipoEntrega.values:
        errores['tipo_entrega'] = 'Elige retiro en tienda o delivery.'
    elif tipo_entrega == Venta.TipoEntrega.DELIVERY and not config.delivery_activo:
        errores['tipo_entrega'] = 'Esta tienda no tiene delivery por ahora.'

    direccion = None
    if tipo_entrega == Venta.TipoEntrega.DELIVERY:
        try:
            direccion = cliente.direcciones.filter(pk=datos.get('direccion') or None).first()
        except ValidationError:
            direccion = None
        if direccion is None:
            errores['direccion'] = 'Elige o agrega la dirección de entrega.'

    metodo = datos.get('metodo_pago')
    if metodo not in dict(metodos_disponibles(config, tipo_entrega)):
        errores['metodo_pago'] = 'Elige un método de pago de la lista.'
    elif metodo in MONEDA_METODO:
        if not comprobante:
            errores['comprobante'] = 'Sube la captura del comprobante de pago.'
        if metodo != MetodoPago.ZELLE and not (datos.get('referencia') or '').strip():
            errores['referencia'] = 'Escribe el número de referencia del pago.'

    resumen = resumen_carrito(cliente, sede)
    if not resumen['lineas']:
        errores['__all__'] = 'Tu carrito está vacío.'
    elif any(l['problema'] for l in resumen['lineas']):
        errores['__all__'] = 'Hay productos de tu carrito que no se pueden pedir así; revísalos.'
    tasa = resumen['tasa']
    if metodo in MONEDA_METODO and MONEDA_METODO[metodo] == Moneda.VES and tasa is None:
        errores['metodo_pago'] = 'La tienda no tiene la tasa del día registrada; elige Zelle o intenta más tarde.'
    if errores:
        raise ValidationError(errores)

    envio = config.costo_delivery if tipo_entrega == Venta.TipoEntrega.DELIVERY else Decimal(0)
    with transaction.atomic():
        venta = Venta.objects.create(
            sede=sede,
            canal=Venta.Canal.ECOMMERCE,
            estado=Venta.Estado.PENDIENTE,
            tipo_entrega=tipo_entrega,
            cliente=cliente,
            tipo_cliente=cliente.tipo_cliente,
            direccion_entrega=direccion,
            costo_envio=envio,
            pagar_al_retirar=metodo == MetodoPago.EFECTIVO,
            tasa_cambio_aplicada=tasa.tasa if tasa else None,
            observaciones=(datos.get('observaciones') or '').strip() or None,
        )
        for linea in resumen['lineas']:
            DetalleVenta.objects.create(
                venta=venta, producto=linea['producto'], cantidad=linea['cantidad'], precio_unitario=linea['precio']
            )
        venta.subtotal = resumen['subtotal']
        venta.total = resumen['subtotal'] + envio
        venta.save(update_fields=['subtotal', 'total'])

        if metodo in MONEDA_METODO:
            en_bolivares = MONEDA_METODO[metodo] == Moneda.VES
            Pago.objects.create(
                venta=venta,
                metodo_pago=metodo,
                moneda=MONEDA_METODO[metodo],
                monto=redondear(venta.total * tasa.tasa) if en_bolivares else venta.total,
                tasa_cambio_aplicada=tasa.tasa if en_bolivares else None,
                referencia=(datos.get('referencia') or '').strip()[:60] or None,
                comprobante_url=comprobante,
            )
        DetalleCarrito.objects.filter(carrito__cliente=cliente).delete()
    return venta
