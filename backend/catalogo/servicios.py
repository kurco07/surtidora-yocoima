"""Alta, edición y baja de productos desde el panel (HU1, HU2)."""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone

from tenants.models import Moneda, Sede

from .models import (
    CategoriaProducto,
    Marca,
    PrecioProducto,
    Producto,
    ProductoSede,
    TipoCliente,
    TipoVenta,
    UnidadMedida,
)

UNIDADES_FRACCIONADAS = [UnidadMedida.KG, UnidadMedida.G, UnidadMedida.L, UnidadMedida.ML]


def _decimal(valor, campo, errores, obligatorio=False):
    if valor in (None, ''):
        if obligatorio:
            errores[campo] = 'Este campo es obligatorio.'
        return None
    try:
        numero = Decimal(str(valor))
    except InvalidOperation:
        errores[campo] = 'Debe ser un número.'
        return None
    if numero < 0:
        errores[campo] = 'No puede ser negativo.'
        return None
    return numero


def _buscar(modelo, valor, campo, errores, obligatorio=False):
    if not valor:
        if obligatorio:
            errores[campo] = 'Este campo es obligatorio.'
        return None
    objeto = modelo.objects.filter(pk=valor).first()
    if objeto is None:
        errores[campo] = 'No existe o es de otra empresa.'
    return objeto


def _aplicar_campos(producto, datos, errores):
    """Copia los datos del formulario al producto, con las reglas de venta:
    - fraccionado: se mide en kg, g, l o ml;
    - por unidad: se mide en unidades y puede declarar su contenido;
    - presentación: siempre por unidad, con contenido obligatorio."""
    producto.nombre = (datos.get('nombre') or '').strip()
    if not producto.nombre:
        errores['nombre'] = 'Este campo es obligatorio.'
    producto.categoria = _buscar(CategoriaProducto, datos.get('categoria'), 'categoria', errores, obligatorio=True)
    producto.marca = _buscar(Marca, datos.get('marca'), 'marca', errores)
    producto.descripcion = (datos.get('descripcion') or '').strip() or None
    producto.codigo_barras = (datos.get('codigo_barras') or '').strip() or None
    producto.activo = bool(datos.get('activo', True))
    producto.stock_minimo = _decimal(datos.get('stock_minimo'), 'stock_minimo', errores) or Decimal(0)

    base = _buscar(Producto, datos.get('producto_base'), 'producto_base', errores)
    producto.producto_base = base
    producto.contenido_neto = _decimal(datos.get('contenido_neto'), 'contenido_neto', errores)
    producto.unidad_contenido = datos.get('unidad_contenido') or None

    if datos.get('fraccionado') and not base:
        producto.tipo_venta = TipoVenta.FRACCIONADO
        producto.unidad_medida = datos.get('unidad_medida')
        if producto.unidad_medida not in UNIDADES_FRACCIONADAS:
            errores['unidad_medida'] = 'Elige kg, g, l o ml.'
        # Un producto a granel no declara contenido por unidad.
        producto.contenido_neto = producto.unidad_contenido = None
    else:
        producto.tipo_venta = TipoVenta.UNIDAD
        producto.unidad_medida = UnidadMedida.UNIDAD

    if producto.contenido_neto is not None and producto.contenido_neto <= 0:
        errores['contenido_neto'] = 'Debe ser mayor que cero.'
    if (producto.contenido_neto is None) != (producto.unidad_contenido is None) and 'contenido_neto' not in errores:
        errores['contenido_neto'] = 'Indica la cantidad y su unidad, o deja ambas vacías.'
    if base and producto.contenido_neto is None:
        errores['contenido_neto'] = 'Una presentación debe indicar cuánto trae (ej. 500 g).'


def _actualizar_precios(producto, datos, errores):
    """Si el precio general cambió, se crea uno nuevo (queda el historial)."""
    ahora = timezone.now()
    for campo, nombre_tipo in [('precio_detal', TipoCliente.DETAL), ('precio_mayorista', TipoCliente.MAYORISTA)]:
        nuevo = _decimal(datos.get(campo), campo, errores)
        if nuevo is None:
            continue
        tipo = TipoCliente.objects.get(nombre=nombre_tipo)
        actual = producto.precio_vigente(tipo, None)
        if actual is None or actual.precio != nuevo or actual.moneda != Moneda.USD:
            PrecioProducto.objects.create(
                producto=producto, tipo_cliente=tipo, sede=None, precio=nuevo, moneda=Moneda.USD, vigente_desde=ahora
            )


def _actualizar_sedes(producto, sedes_ids, sedes_editables):
    """Disponible en las sedes marcadas; en las demás se desmarca (se conserva
    el historial). Solo se tocan las sedes editables: un administrador que no
    ve una sede no puede desmarcarla sin querer."""
    marcadas = {str(s) for s in sedes_ids}
    for sede in sedes_editables:
        asignacion = ProductoSede.objects.filter(producto=producto, sede=sede).first()
        if str(sede.id) in marcadas:
            if asignacion is None:
                ProductoSede.objects.create(producto=producto, sede=sede)
            elif not asignacion.disponible:
                asignacion.disponible = True
                asignacion.save(update_fields=['disponible'])
        elif asignacion and asignacion.disponible:
            asignacion.disponible = False
            asignacion.save(update_fields=['disponible'])


def guardar_producto(datos, producto=None, sedes_editables=None):
    """Crea (producto=None) o actualiza un producto con sus precios y sedes.
    `sedes_editables`: las sedes cuya disponibilidad se puede cambiar (por
    defecto, todas las de la empresa).
    Si algo no es válido no se guarda nada y se lanza ValidationError con un
    mensaje por campo."""
    producto = producto or Producto()
    errores = {}
    _aplicar_campos(producto, datos, errores)
    if errores:
        raise ValidationError(errores)
    with transaction.atomic():
        producto.full_clean()
        producto.save()
        _actualizar_precios(producto, datos, errores)
        if errores:
            raise ValidationError(errores)
        if 'sedes' in datos:
            editables = Sede.objects.all() if sedes_editables is None else sedes_editables
            _actualizar_sedes(producto, datos['sedes'] or [], editables)
    return producto


def eliminar_producto(producto):
    """Solo se puede borrar un producto sin lotes, ventas ni presentaciones;
    si no, hay que desactivarlo (así se conserva el historial)."""
    try:
        with transaction.atomic():
            producto.delete()
    except ProtectedError as error:
        raise ValidationError(
            'No se puede eliminar: ya tiene lotes, ventas o presentaciones. '
            'Desactívalo para que deje de venderse sin perder el historial.'
        ) from error
