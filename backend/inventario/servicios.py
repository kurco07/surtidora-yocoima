"""Entrada de mercancía (HU3), ajustes manuales del inventario (mermas, HU11,
y correcciones de conteo) y fraccionamiento o reempaque (HU10)."""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from catalogo.models import ProductoSede, TipoVenta, UnidadMedida
from proveedores.models import Proveedor

from .models import CausaMerma, Fraccionamiento, Lote, Merma, MovimientoInventario, TipoMovimiento


def _decimal(valor, campo, errores):
    if valor in (None, ''):
        errores[campo] = 'Este campo es obligatorio.'
        return None
    try:
        return Decimal(str(valor))
    except InvalidOperation:
        errores[campo] = 'Debe ser un número.'
        return None


def _fecha(valor, campo, errores, obligatoria=False):
    if valor in (None, ''):
        if obligatoria:
            errores[campo] = 'Este campo es obligatorio.'
        return None
    try:
        return date.fromisoformat(str(valor))
    except ValueError:
        errores[campo] = 'Fecha no válida.'
        return None


def numero_sugerido(producto, sede, fecha):
    """Código de lote cuando el proveedor no trae uno: 3 letras del producto,
    la fecha de ingreso y un consecutivo del día (ej. LEV-251009-2)."""
    letras = re.sub(r'[^A-Z]', '', producto.nombre.upper())[:3] or 'LOT'
    prefijo = f'{letras}-{fecha:%y%m%d}-'
    del_dia = Lote.objects.filter(sede=sede, numero_lote__startswith=prefijo).count()
    return f'{prefijo}{del_dia + 1}'


def registrar_entrada(*, producto, sede, usuario, datos):
    """Crea el lote y su movimiento de entrada; el stock de la sede sube solo
    (es la suma de los lotes). Lanza ValidationError con errores por campo."""
    errores = {}
    hoy = timezone.localdate()

    cantidad = _decimal(datos.get('cantidad'), 'cantidad', errores)
    if cantidad is not None:
        if cantidad <= 0:
            errores['cantidad'] = 'Debe ser mayor que cero.'
        elif producto.tipo_venta == TipoVenta.UNIDAD and cantidad != cantidad.to_integral_value():
            errores['cantidad'] = 'Este producto se cuenta por unidades enteras.'

    costo = _decimal(datos.get('costo_unitario'), 'costo_unitario', errores)
    if costo is not None and costo < 0:
        errores['costo_unitario'] = 'No puede ser negativo.'

    ingreso = _fecha(datos.get('fecha_ingreso'), 'fecha_ingreso', errores, obligatoria=True)
    if ingreso and ingreso > hoy:
        errores['fecha_ingreso'] = 'No puede ser una fecha futura.'
    vencimiento = _fecha(datos.get('fecha_vencimiento'), 'fecha_vencimiento', errores)
    if ingreso and vencimiento and vencimiento <= ingreso:
        errores['fecha_vencimiento'] = 'Debe ser posterior a la fecha de ingreso.'

    proveedor = None
    if datos.get('proveedor'):
        try:
            proveedor = Proveedor.objects.filter(pk=datos['proveedor']).first()
        except ValidationError:
            proveedor = None
        if proveedor is None:
            errores['proveedor'] = 'No existe o es de otra empresa.'

    if not producto.activo:
        errores['__all__'] = 'El producto está inactivo; actívalo en el catálogo antes de recibir mercancía.'
    elif not ProductoSede.objects.filter(producto=producto, sede=sede).exists():
        errores['__all__'] = (
            f'El producto no está habilitado en {sede.nombre}. '
            'El administrador debe habilitarlo en el catálogo.'
        )

    if errores:
        raise ValidationError(errores)

    numero_lote = (datos.get('numero_lote') or '').strip().upper()
    with transaction.atomic():
        lote = Lote(
            sede=sede,
            producto=producto,
            proveedor=proveedor,
            numero_lote=numero_lote or numero_sugerido(producto, sede, ingreso),
            fecha_ingreso=ingreso,
            fecha_vencimiento=vencimiento,
            cantidad_inicial=cantidad,
            cantidad_actual=cantidad,
            costo_unitario=costo,
        )
        lote.full_clean()
        lote.save()
        MovimientoInventario.objects.create(
            lote=lote, usuario=usuario, tipo_movimiento=TipoMovimiento.ENTRADA, cantidad=cantidad
        )
    return lote


def registrar_ajuste(*, lote, usuario, datos):
    """Ajuste manual sobre un lote. `datos['tipo']`:
    - 'merma': baja por vencido, dañado, defectuoso u otro (crea la merma);
    - 'correccion': corrige un conteo físico, sumando o restando
      (`datos['direccion']` = 'entrada' o 'salida'); el motivo es obligatorio.
    Devuelve el movimiento creado. Lanza ValidationError con errores por campo."""
    errores = {}
    tipo = datos.get('tipo')
    if tipo not in ('merma', 'correccion'):
        raise ValidationError({'tipo': 'Elige merma o corrección.'})
    salida = tipo == 'merma' or datos.get('direccion') == 'salida'
    if tipo == 'correccion' and datos.get('direccion') not in ('entrada', 'salida'):
        errores['direccion'] = 'Indica si la corrección suma o resta.'

    cantidad = _decimal(datos.get('cantidad'), 'cantidad', errores)
    if cantidad is not None:
        if cantidad <= 0:
            errores['cantidad'] = 'Debe ser mayor que cero.'
        elif lote.producto.tipo_venta == TipoVenta.UNIDAD and cantidad != cantidad.to_integral_value():
            errores['cantidad'] = 'Este producto se cuenta por unidades enteras.'

    observaciones = (datos.get('observaciones') or '').strip() or None
    causa = datos.get('causa')
    if tipo == 'merma' and causa not in CausaMerma.values:
        errores['causa'] = 'Elige la causa de la merma.'
    if not observaciones and (tipo == 'correccion' or causa == CausaMerma.OTRO):
        errores['observaciones'] = 'Explica el motivo del ajuste.'
    if errores:
        raise ValidationError(errores)

    with transaction.atomic():
        lote = Lote.objects.select_for_update().select_related('producto').get(pk=lote.pk)
        if salida and cantidad > lote.cantidad_actual:
            raise ValidationError(
                {'cantidad': f'El lote solo tiene {lote.cantidad_actual.normalize():f} disponibles.'}
            )
        merma = None
        if tipo == 'merma':
            merma = Merma.objects.create(
                lote=lote, usuario=usuario, cantidad=cantidad, causa=causa, observaciones=observaciones
            )
        cambio = -cantidad if salida else cantidad
        lote.cantidad_actual += cambio
        lote.save(update_fields=['cantidad_actual'])
        return MovimientoInventario.objects.create(
            lote=lote,
            usuario=usuario,
            merma=merma,
            tipo_movimiento=TipoMovimiento.MERMA if merma else TipoMovimiento.AJUSTE,
            cantidad=cambio,
            observaciones=observaciones,
        )


# Cuánto vale cada unidad en la unidad "grande" de su magnitud (kg, l o unidad).
FACTORES = {
    UnidadMedida.KG: Decimal(1),
    UnidadMedida.G: Decimal('0.001'),
    UnidadMedida.L: Decimal(1),
    UnidadMedida.ML: Decimal('0.001'),
    UnidadMedida.UNIDAD: Decimal(1),
}


def consumo_teorico(presentacion, base, unidades):
    """Cuánto del producto base (en su unidad) llevan `unidades` de la
    presentación. Ej. 20 bolsas de 500 g de un saco en kg -> 10 kg."""
    por_unidad = presentacion.contenido_neto * FACTORES[presentacion.unidad_contenido] / FACTORES[base.unidad_medida]
    return (por_unidad * unidades).quantize(Decimal('0.001'), rounding=ROUND_HALF_UP)


def registrar_fraccionamiento(*, lote_origen, presentacion, usuario, datos):
    """Reempaque: saca del lote origen lo que llevan las unidades armadas (o
    más, si se indica `cantidad_consumida` por pérdida en el proceso) y crea
    el lote de la presentación con el mismo código y vencimiento. El costo de
    cada unidad es el costo de lo consumido repartido entre las unidades.
    Devuelve el fraccionamiento. Lanza ValidationError con errores por campo."""
    errores = {}
    base = lote_origen.producto
    if presentacion.producto_base_id != base.id:
        raise ValidationError({'presentacion': f'Esa presentación no sale de {base.nombre}.'})
    if not presentacion.activo:
        errores['presentacion'] = 'La presentación está inactiva en el catálogo.'
    elif not presentacion.contenido_neto or not presentacion.unidad_contenido:
        errores['presentacion'] = 'La presentación no tiene su contenido registrado en el catálogo.'
    elif not ProductoSede.objects.filter(producto=presentacion, sede=lote_origen.sede).exists():
        errores['presentacion'] = f'La presentación no está habilitada en {lote_origen.sede.nombre}.'

    unidades = _decimal(datos.get('unidades'), 'unidades', errores)
    if unidades is not None and (unidades <= 0 or unidades != unidades.to_integral_value()):
        errores['unidades'] = 'Escribe un número entero de unidades, mayor que cero.'
    if errores:
        raise ValidationError(errores)

    teorico = consumo_teorico(presentacion, base, unidades)
    consumida = teorico
    if datos.get('cantidad_consumida') not in (None, ''):
        consumida = _decimal(datos.get('cantidad_consumida'), 'cantidad_consumida', errores)
        if consumida is not None and consumida < teorico:
            errores['cantidad_consumida'] = (
                f'No puede ser menos de lo que llevan las unidades ({teorico.normalize():f} {base.unidad_medida}).'
            )
    if errores:
        raise ValidationError(errores)

    with transaction.atomic():
        origen = Lote.objects.select_for_update().get(pk=lote_origen.pk)
        if consumida > origen.cantidad_actual:
            raise ValidationError(
                {
                    'unidades': f'El lote solo tiene {origen.cantidad_actual.normalize():f} '
                    f'{base.unidad_medida}; esas unidades necesitan {consumida.normalize():f}.'
                }
            )
        resultante = Lote(
            sede=origen.sede,
            producto=presentacion,
            proveedor=None,
            numero_lote=origen.numero_lote,
            fecha_ingreso=timezone.localdate(),
            fecha_vencimiento=origen.fecha_vencimiento,
            cantidad_inicial=unidades,
            cantidad_actual=unidades,
            costo_unitario=(origen.costo_unitario * consumida / unidades).quantize(Decimal('0.0001')),
        )
        resultante.full_clean()
        resultante.save()
        origen.cantidad_actual -= consumida
        origen.save(update_fields=['cantidad_actual'])
        fraccionamiento = Fraccionamiento.objects.create(
            lote_origen=origen,
            lote_resultante=resultante,
            usuario=usuario,
            cantidad_origen_consumida=consumida,
            cantidad_resultante_generada=unidades,
        )
        MovimientoInventario.objects.create(
            lote=origen,
            usuario=usuario,
            fraccionamiento=fraccionamiento,
            tipo_movimiento=TipoMovimiento.FRACCIONAMIENTO_SALIDA,
            cantidad=-consumida,
        )
        MovimientoInventario.objects.create(
            lote=resultante,
            usuario=usuario,
            fraccionamiento=fraccionamiento,
            tipo_movimiento=TipoMovimiento.FRACCIONAMIENTO_ENTRADA,
            cantidad=unidades,
        )
    return fraccionamiento
