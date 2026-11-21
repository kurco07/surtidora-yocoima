"""Gestión de pedidos online desde la bandeja del panel (HU17).

Flujo: pendiente --aprobar--> aprobado --> en_empaque --> listo_despacho
  - retiro en tienda: listo --> entregado ("retirado"). Lo marca el cajero en
    el POS cuando el cliente llega (y lo cobra si eligió pagar al retirar);
    el encargado también puede marcarlo desde la bandeja si ya pagó online;
  - delivery: listo --> en_camino --> entregado.
Sin área de despacho (ConfiguracionTienda.despacho_activo) el flujo es corto:
aprobado --> listo --> entregado/retirado, sin "en empaque" ni "en camino".
Rechazar (solo pendiente) y cancelar (después de aprobado) terminan en
`cancelada` con un motivo que ve el cliente; cancelar devuelve el stock.

El stock se descuenta al APROBAR (FEFO), con el precio que el cliente vio al
pedir. Cada paso queda en `nota_interna` (quién y cuándo), que solo ve el
personal."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from caja.models import TasaCambio, TurnoCaja
from inventario.models import Lote, MovimientoInventario, TipoMovimiento
from tenants.models import ConfiguracionTienda

from .models import Pago, Venta
from .servicios import _descontar_fefo, registrar_pagos

E = Venta.Estado

# acción -> (estados desde los que se puede, estado al que pasa)
AVANCES = {
    'empaque': ({E.APROBADO}, E.EN_EMPAQUE),
    'listo': ({E.APROBADO, E.EN_EMPAQUE}, E.LISTO_DESPACHO),
    'en_camino': ({E.LISTO_DESPACHO}, E.EN_CAMINO),
    'entregado': ({E.LISTO_DESPACHO, E.EN_CAMINO}, E.ENTREGADO),
}
CANCELABLES = {E.APROBADO, E.EN_EMPAQUE, E.LISTO_DESPACHO, E.EN_CAMINO}


def es_retiro(venta):
    return venta.tipo_entrega == Venta.TipoEntrega.RETIRO_TIENDA


# Para el historial interno: qué se hizo en cada avance.
TEXTOS_AVANCE = {
    'empaque': lambda venta: 'Pasó a empaque',
    'listo': lambda venta: 'Marcado como listo',
    'en_camino': lambda venta: 'Salió a entregar',
    'entregado': lambda venta: 'Retirado en tienda' if es_retiro(venta) else 'Entregado',
}


def _bloquear(venta):
    venta = Venta.objects.select_for_update().get(pk=venta.pk)
    if venta.canal != Venta.Canal.ECOMMERCE:
        raise ValidationError('Solo los pedidos online se gestionan desde la bandeja.')
    return venta


def _anotar(venta, texto):
    """Agrega una línea al historial interno (solo lo ve el personal)."""
    marca = timezone.localtime().strftime('%d/%m %H:%M')
    venta.nota_interna = '\n'.join(filter(None, [venta.nota_interna, f'[{marca}] {texto}']))


def _motivo(motivo, mensaje):
    motivo = (motivo or '').strip()
    if not motivo:
        raise ValidationError({'motivo': mensaje})
    return motivo[:300]


def aprobar(venta, usuario):
    """Confirma el pedido: valida el pago online (si lo hay) y descuenta el
    stock de los lotes (FEFO). Si no alcanza el stock, no cambia nada."""
    with transaction.atomic():
        venta = _bloquear(venta)
        if venta.estado != E.PENDIENTE:
            raise ValidationError('Solo se aprueban pedidos pendientes.')
        pago = venta.pagos.filter(tipo=Pago.Tipo.COBRO).first()
        if not venta.pagar_al_retirar and pago is None:
            raise ValidationError('El pedido no tiene pago registrado.')

        for detalle in list(venta.detalles.filter(lote__isnull=True).select_related('producto')):
            producto, cantidad, precio = detalle.producto, detalle.cantidad, detalle.precio_unitario
            detalle.delete()
            _descontar_fefo(venta, producto, cantidad, precio, usuario)

        venta.subtotal = sum((d.subtotal for d in venta.detalles.all()), Decimal(0))
        venta.total = venta.subtotal + venta.costo_envio
        venta.estado = E.APROBADO
        _anotar(venta, f'{"Confirmado" if venta.pagar_al_retirar else "Pago aprobado"} por {usuario.nombre}')
        venta.save(update_fields=['subtotal', 'total', 'estado', 'nota_interna'])
        if pago is not None:
            pago.validado = True
            pago.validado_por = usuario
            pago.save(update_fields=['validado', 'validado_por'])
    return venta


def rechazar(venta, usuario, motivo):
    """Pago no válido (no llegó, monto distinto…): el pedido se cancela. No
    hubo descuento de stock porque nunca se aprobó."""
    motivo = _motivo(motivo, 'Escribe el motivo; el cliente lo verá.')
    with transaction.atomic():
        venta = _bloquear(venta)
        if venta.estado != E.PENDIENTE:
            raise ValidationError('Solo se rechazan pedidos pendientes; si ya fue aprobado, cancélalo.')
        _anotar(venta, f'Rechazado por {usuario.nombre}: {motivo}')
        venta.motivo_cancelacion = motivo
        venta.estado = E.CANCELADA
        venta.save(update_fields=['estado', 'motivo_cancelacion', 'nota_interna'])
    return venta


def avanzar(venta, usuario, accion):
    desde, hacia = AVANCES[accion]
    with transaction.atomic():
        venta = _bloquear(venta)
        if venta.estado not in desde:
            raise ValidationError(f'El pedido está "{venta.get_estado_display()}": no se puede hacer eso ahora.')
        delivery = not es_retiro(venta)
        if accion == 'en_camino' and not delivery:
            raise ValidationError('Es un retiro en tienda: no sale a la calle.')
        if accion in ('empaque', 'en_camino') and not ConfiguracionTienda.actual().despacho_activo:
            raise ValidationError('Esta tienda no usa el área de despacho: marca el pedido como listo.')
        if accion == 'entregado':
            con_despacho = ConfiguracionTienda.actual().despacho_activo
            if delivery and con_despacho and venta.estado != E.EN_CAMINO:
                raise ValidationError('Un delivery se marca entregado cuando ya salió (En camino).')
            if venta.pagar_al_retirar:
                raise ValidationError('Este pedido se paga al retirarlo: cóbralo en el POS.')
        venta.estado = hacia
        _anotar(venta, f'{TEXTOS_AVANCE[accion](venta)} por {usuario.nombre}')
        venta.save(update_fields=['estado', 'nota_interna'])
    return venta


def cancelar(venta, usuario, motivo):
    """Cancela un pedido ya aprobado y devuelve el stock a sus lotes. Si el
    cliente ya había pagado, el reintegro se hace por fuera del sistema."""
    motivo = _motivo(motivo, 'Escribe el motivo de la cancelación; el cliente lo verá.')
    with transaction.atomic():
        venta = _bloquear(venta)
        if venta.estado not in CANCELABLES:
            raise ValidationError(f'Un pedido "{venta.get_estado_display()}" no se puede cancelar.')
        for detalle in venta.detalles.filter(lote__isnull=False):
            lote = Lote.objects.select_for_update().get(pk=detalle.lote_id)
            lote.cantidad_actual += detalle.cantidad
            lote.save(update_fields=['cantidad_actual'])
            MovimientoInventario.objects.create(
                lote=lote,
                usuario=usuario,
                venta=venta,
                tipo_movimiento=TipoMovimiento.AJUSTE,
                cantidad=detalle.cantidad,
                observaciones=f'Devolución: pedido #{venta.numero} cancelado',
            )
        _anotar(venta, f'Cancelado por {usuario.nombre}: {motivo}')
        venta.motivo_cancelacion = motivo
        venta.estado = E.CANCELADA
        venta.save(update_fields=['estado', 'motivo_cancelacion', 'nota_interna'])
    return venta


def _listo_para_retirar(venta, sede):
    if venta.sede_id != sede.id:
        raise ValidationError('El pedido es de otra sede.')
    if not es_retiro(venta):
        raise ValidationError('Es un pedido con delivery: no se retira en tienda.')
    if venta.estado != E.LISTO_DESPACHO:
        raise ValidationError('El pedido todavía no está listo para retirar.')


def cobrar_al_retirar(venta, turno, usuario, pagos):
    """El cliente retira en tienda y paga en la caja: los pagos entran al
    turno del cajero (y a su arqueo) y el pedido queda retirado."""
    with transaction.atomic():
        turno = TurnoCaja.objects.select_for_update().select_related('caja__sede').get(pk=turno.pk)
        if turno.estado != TurnoCaja.Estado.ABIERTO or turno.usuario_id != usuario.id:
            raise ValidationError('Necesitas tu turno de caja abierto.')
        venta = _bloquear(venta)
        if not venta.pagar_al_retirar:
            raise ValidationError('Este pedido ya se pagó en línea: solo entrégalo.')
        _listo_para_retirar(venta, turno.caja.sede)
        if not pagos:
            raise ValidationError('Registra el pago.')
        registrar_pagos(venta, pagos, TasaCambio.vigente(venta.sede), usuario)
        venta.turno_caja = turno
        venta.usuario = usuario
        venta.estado = E.ENTREGADO
        _anotar(venta, f'Cobrado y retirado en {turno.caja.nombre}, atendió {usuario.nombre}')
        venta.save(update_fields=['turno_caja', 'usuario', 'estado', 'nota_interna'])
    return venta


def entregar_en_tienda(venta, usuario, sede):
    """El cliente retira en la caja un pedido que ya pagó en línea: no hay
    cobro, solo se marca retirado y queda quién lo entregó."""
    with transaction.atomic():
        venta = _bloquear(venta)
        if venta.pagar_al_retirar:
            raise ValidationError('Este pedido se paga al retirar: cóbralo.')
        _listo_para_retirar(venta, sede)
        venta.estado = E.ENTREGADO
        _anotar(venta, f'Retirado en tienda, entregó {usuario.nombre}')
        venta.save(update_fields=['estado', 'nota_interna'])
    return venta
