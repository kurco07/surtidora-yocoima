"""Proveedores y órdenes de compra desde el panel.

Flujo de una orden: borrador --enviar--> pendiente --aprobar--> aprobada
--recibir--> recibida. El administrador también puede aprobar un borrador
directamente. Rechazar (pendiente) y cancelar (antes de recibir) la cierran.
Al recibir se crea un lote por línea con lo que realmente llegó (entrada de
inventario, HU3): el stock sube solo."""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone

from catalogo.models import CategoriaProducto, Producto, TipoVenta
from inventario.servicios import registrar_entrada

from .models import DetalleOrdenCompra, OrdenCompra, Proveedor

E = OrdenCompra.Estado


def _texto(datos, campo, largo=None):
    valor = (datos.get(campo) or '').strip() or None
    return valor[:largo] if valor and largo else valor


def _por_id(consulta, valor):
    if not valor:
        return None
    try:
        return consulta.filter(pk=valor).first()
    except ValidationError:
        return None


# --- Proveedores ------------------------------------------------------------


def guardar_proveedor(datos, proveedor=None):
    proveedor = proveedor or Proveedor()
    errores = {}
    proveedor.nombre = ' '.join((datos.get('nombre') or '').split())[:150]
    if not proveedor.nombre:
        errores['nombre'] = 'Este campo es obligatorio.'
    email = _texto(datos, 'email', 150)
    if email:
        try:
            validate_email(email)
        except ValidationError:
            errores['email'] = 'Escribe un correo válido.'
    proveedor.email = email.lower() if email else None
    proveedor.rif = _texto(datos, 'rif', 30)
    proveedor.telefono = _texto(datos, 'telefono', 30)
    proveedor.direccion = _texto(datos, 'direccion')
    proveedor.entrega_estimada = _texto(datos, 'entrega_estimada', 60)
    proveedor.forma_pago = _texto(datos, 'forma_pago', 80)
    proveedor.nota = _texto(datos, 'nota')
    proveedor.activo = bool(datos.get('activo', True))
    proveedor.categoria_principal = None
    if datos.get('categoria_principal'):
        proveedor.categoria_principal = _por_id(CategoriaProducto.objects.all(), datos['categoria_principal'])
        if proveedor.categoria_principal is None:
            errores['categoria_principal'] = 'Esa categoría no existe.'
    if errores:
        raise ValidationError(errores)
    proveedor.save()
    return proveedor


def eliminar_proveedor(proveedor):
    try:
        with transaction.atomic():
            proveedor.delete()
    except ProtectedError:
        raise ValidationError(
            'Este proveedor ya tiene lotes u órdenes de compra. Desactívalo en lugar de eliminarlo para conservar el historial.'
        )


# --- Órdenes de compra ------------------------------------------------------


def _decimal(valor):
    try:
        numero = Decimal(str(valor))
    except InvalidOperation:
        return None
    return numero if numero.is_finite() else None


def _leer_lineas(lineas):
    """[(producto, cantidad, costo)] o ValidationError con un texto claro."""
    if not lineas:
        raise ValidationError({'lineas': 'Agrega al menos un producto.'})
    leidas, vistos = [], set()
    for linea in lineas:
        producto = _por_id(Producto.objects.all(), linea.get('producto'))
        if producto is None:
            raise ValidationError({'lineas': 'Uno de los productos no existe.'})
        if producto.id in vistos:
            raise ValidationError({'lineas': f'"{producto}" está repetido: súmalo en una sola línea.'})
        vistos.add(producto.id)
        cantidad = _decimal(linea.get('cantidad'))
        if cantidad is None or cantidad <= 0:
            raise ValidationError({'lineas': f'La cantidad de "{producto}" debe ser mayor que cero.'})
        if producto.tipo_venta == TipoVenta.UNIDAD and cantidad != cantidad.to_integral_value():
            raise ValidationError({'lineas': f'"{producto}" se compra por unidades enteras.'})
        costo = _decimal(linea.get('costo_unitario'))
        if costo is None or costo < 0:
            raise ValidationError({'lineas': f'Escribe el costo de "{producto}" (0 o más).'})
        leidas.append((producto, cantidad.quantize(Decimal('0.001')), costo.quantize(Decimal('0.0001'))))
    return leidas


def guardar_orden(datos, usuario, sedes, orden=None):
    """Crea o edita un borrador. `sedes`: las sedes del usuario."""
    if orden is not None and orden.estado != E.BORRADOR:
        raise ValidationError('Solo se edita una orden en borrador.')
    errores = {}
    proveedor = _por_id(Proveedor.objects.filter(activo=True), datos.get('proveedor'))
    if proveedor is None:
        errores['proveedor'] = 'Elige un proveedor activo.'
    sede = _por_id(sedes, datos.get('sede'))
    if sede is None:
        errores['sede'] = 'Elige una de tus sedes.'
    try:
        lineas = _leer_lineas(datos.get('lineas') or [])
    except ValidationError as exc:
        errores.update(exc.message_dict)
    if errores:
        raise ValidationError(errores)

    with transaction.atomic():
        if orden is None:
            orden = OrdenCompra(solicitada_por=usuario)
        orden.proveedor = proveedor
        orden.sede = sede
        orden.nota = _texto(datos, 'nota')
        orden.total = sum(((c * k).quantize(Decimal('0.01')) for _, c, k in lineas), Decimal(0))
        orden.save()
        orden.detalles.all().delete()
        DetalleOrdenCompra.objects.bulk_create(
            [
                DetalleOrdenCompra(orden=orden, producto=p, cantidad=c, costo_unitario=k, tenant_id=orden.tenant_id)
                for p, c, k in lineas
            ]
        )
    return orden


def _bloquear(orden):
    return OrdenCompra.objects.select_for_update().get(pk=orden.pk)


def enviar(orden):
    with transaction.atomic():
        orden = _bloquear(orden)
        if orden.estado != E.BORRADOR:
            raise ValidationError('Solo se envía a aprobación una orden en borrador.')
        orden.estado = E.PENDIENTE
        orden.save(update_fields=['estado'])
    return orden


def aprobar(orden, usuario, comentario=None):
    with transaction.atomic():
        orden = _bloquear(orden)
        if orden.estado not in (E.BORRADOR, E.PENDIENTE):
            raise ValidationError('Esta orden ya no se puede aprobar.')
        orden.estado = E.APROBADA
        orden.revisada_por = usuario
        orden.comentario_revision = (comentario or '').strip() or None
        orden.save(update_fields=['estado', 'revisada_por', 'comentario_revision'])
    return orden


def rechazar(orden, usuario, comentario):
    comentario = (comentario or '').strip()
    if not comentario:
        raise ValidationError({'comentario': 'Escribe por qué se rechaza.'})
    with transaction.atomic():
        orden = _bloquear(orden)
        if orden.estado != E.PENDIENTE:
            raise ValidationError('Solo se rechaza una orden pendiente de aprobación.')
        orden.estado = E.RECHAZADA
        orden.revisada_por = usuario
        orden.comentario_revision = comentario
        orden.save(update_fields=['estado', 'revisada_por', 'comentario_revision'])
    return orden


def cancelar(orden):
    with transaction.atomic():
        orden = _bloquear(orden)
        if orden.estado not in (E.BORRADOR, E.PENDIENTE, E.APROBADA):
            raise ValidationError('Esta orden ya no se puede cancelar.')
        orden.estado = E.CANCELADA
        orden.save(update_fields=['estado'])
    return orden


def recibir(orden, usuario, datos):
    """Recepción de la mercancía: por cada línea, lo que llegó (puede ser
    menos, o 0 si no llegó), su vencimiento, el código de lote y el costo
    real. Crea un lote por línea recibida en la sede de la orden.

    datos: {'fecha_ingreso': 'AAAA-MM-DD', 'lineas': [{'detalle', 'cantidad',
    'fecha_vencimiento', 'numero_lote', 'costo_unitario'}]}"""
    with transaction.atomic():
        orden = _bloquear(orden)
        if orden.estado != E.APROBADA:
            raise ValidationError('Solo se recibe una orden aprobada.')
        detalles = {str(d.id): d for d in orden.detalles.select_related('producto')}
        recibidas = 0
        for linea in datos.get('lineas') or []:
            detalle = detalles.get(str(linea.get('detalle')))
            if detalle is None:
                raise ValidationError({'lineas': 'Una de las líneas no es de esta orden.'})
            cantidad = _decimal(linea.get('cantidad'))
            if cantidad is None or cantidad < 0:
                raise ValidationError({'lineas': f'Escribe cuánto llegó de "{detalle.producto}" (0 si no llegó).'})
            detalle.cantidad_recibida = cantidad
            detalle.save(update_fields=['cantidad_recibida'])
            if cantidad == 0:
                continue
            costo = linea.get('costo_unitario')
            try:
                registrar_entrada(
                    producto=detalle.producto,
                    sede=orden.sede,
                    usuario=usuario,
                    datos={
                        'cantidad': cantidad,
                        'costo_unitario': costo if costo not in (None, '') else detalle.costo_unitario,
                        'fecha_ingreso': datos.get('fecha_ingreso') or timezone.localdate().isoformat(),
                        'fecha_vencimiento': linea.get('fecha_vencimiento'),
                        'proveedor': str(orden.proveedor_id),
                        'numero_lote': linea.get('numero_lote'),
                    },
                )
            except ValidationError as exc:
                mensajes = ' '.join(exc.messages)
                raise ValidationError({'lineas': f'{detalle.producto}: {mensajes}'})
            recibidas += 1
        if recibidas == 0:
            raise ValidationError({'lineas': 'No llegó nada: si la orden no vendrá, cancélala.'})
        orden.estado = E.RECIBIDA
        orden.recibida_por = usuario
        orden.fecha_recepcion = timezone.now()
        orden.save(update_fields=['estado', 'recibida_por', 'fecha_recepcion'])
    return orden
