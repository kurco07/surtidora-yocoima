"""API del catálogo de productos en el panel (maqueta mockup-admin-productos.html).

El catálogo es de toda la empresa: el gerente de sede lo ve (con el stock de
sus sedes) pero solo el administrador lo crea, modifica o elimina."""

from collections import defaultdict

from django.core.exceptions import ValidationError
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from catalogo.models import CategoriaProducto, Marca, PrecioProducto, Producto, ProductoSede, TipoCliente
from catalogo.servicios import eliminar_producto, guardar_producto
from inventario.models import Lote
from .panel import bajo_stock
from .permisos import datos_sedes, exigir_editar_catalogo, exigir_panel, puede_editar_catalogo
from .views import dinero, error, numero


def precios_generales(productos):
    """{(producto_id, nombre_tipo): precio} con el precio general vigente
    (el más reciente que ya empezó a regir)."""
    vigentes = {}
    consulta = (
        PrecioProducto.objects.filter(producto__in=productos, sede__isnull=True)
        .select_related('tipo_cliente')
        .order_by('vigente_desde')
    )
    ahora = timezone.now()
    for precio in consulta:
        if precio.vigente_desde <= ahora:
            vigentes[(precio.producto_id, precio.tipo_cliente.nombre)] = precio
    return vigentes


def ultimos_proveedores(productos):
    """{producto_id: nombre del proveedor del lote más reciente}."""
    proveedores = {}
    for lote in (
        Lote.objects.filter(producto__in=productos, proveedor__isnull=False)
        .select_related('proveedor')
        .order_by('fecha_ingreso')
    ):
        proveedores[lote.producto_id] = lote.proveedor.nombre
    return proveedores


def opciones(sedes):
    """Listas para los filtros y el formulario."""
    categorias = CategoriaProducto.objects.select_related('categoria_padre')
    return {
        'categorias': sorted(
            (
                {
                    'id': str(c.id),
                    'nombre': str(c),
                    'principal_id': str(c.categoria_padre_id or c.id),
                    'es_principal': c.categoria_padre_id is None,
                }
                for c in categorias
            ),
            key=lambda c: c['nombre'],
        ),
        'marcas': [{'id': str(m.id), 'nombre': m.nombre} for m in Marca.objects.all()],
        'sedes': datos_sedes(sedes),
        'bases': [
            {'id': str(p.id), 'nombre': p.nombre, 'unidad': p.unidad_medida}
            for p in Producto.objects.filter(tipo_venta='fraccionado', producto_base__isnull=True)
        ],
    }


def unidad_corta(producto):
    return producto.unidad_medida if producto.tipo_venta == 'fraccionado' else 'uds'


def contenido(producto):
    if producto.contenido_neto is None:
        return None
    return f'{numero(producto.contenido_neto)} {producto.unidad_contenido}'


@api_view(['GET', 'POST'])
def productos(request):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    sedes = sedes_del_usuario(request.user)
    if request.method == 'POST':
        return exigir_editar_catalogo(request.user) or guardar(request.data, sedes)

    lista = Producto.objects.select_related('categoria__categoria_padre', 'marca', 'producto_base')
    texto = (request.query_params.get('q') or '').strip()
    if texto:
        lista = lista.filter(
            Q(nombre__icontains=texto) | Q(codigo_barras__icontains=texto) | Q(marca__nombre__icontains=texto)
        )
    categoria = CategoriaProducto.objects.filter(pk=request.query_params.get('categoria') or None).first()
    if categoria:
        lista = lista.de_categoria(categoria)
    lista = list(lista)

    precios = precios_generales(lista)
    proveedores = ultimos_proveedores(lista)
    stock = dict(
        Lote.objects.filter(producto__in=lista, sede__in=sedes)
        .values_list('producto')
        .annotate(total=Sum('cantidad_actual'))
    )
    bajos = defaultdict(list)
    for alerta in bajo_stock(sedes):
        bajos[alerta['producto_id']].append(alerta['sede'])

    def estado(producto):
        if not producto.activo:
            return 'inactivo'
        if str(producto.id) in bajos:
            return 'bajo'
        return 'ok'

    filas = [
        {
            'id': str(p.id),
            'nombre': p.nombre,
            'categoria': str(p.categoria),
            'marca': p.marca.nombre if p.marca else None,
            'tipo_venta': p.tipo_venta,
            'unidad': unidad_corta(p),
            'contenido': contenido(p),
            'contenido_neto': numero(p.contenido_neto) if p.contenido_neto is not None else None,
            'unidad_contenido': p.unidad_contenido,
            'base': p.producto_base.nombre if p.producto_base else None,
            'precio_detal': dinero(precios[(p.id, TipoCliente.DETAL)].precio)
            if (p.id, TipoCliente.DETAL) in precios
            else None,
            'precio_mayorista': dinero(precios[(p.id, TipoCliente.MAYORISTA)].precio)
            if (p.id, TipoCliente.MAYORISTA) in precios
            else None,
            'stock': numero(stock.get(p.id) or 0),
            'stock_minimo': numero(p.stock_minimo),
            'proveedor': proveedores.get(p.id),
            'estado': estado(p),
            'sedes_bajo_stock': bajos.get(str(p.id), []),
        }
        for p in lista
    ]
    return Response(
        {
            'estadisticas': {
                'productos': Producto.objects.count(),
                'categorias': CategoriaProducto.objects.filter(categoria_padre__isnull=True).count(),
                'bajo_stock': len(bajos),
            },
            **opciones(sedes),
            'puede_editar': puede_editar_catalogo(request.user),
            'productos': filas,
        }
    )


def sedes_del_usuario(usuario):
    return usuario.sedes_permitidas().filter(activa=True)


def detalle(producto, sedes):
    precios = precios_generales([producto])
    stock = {
        fila['sede']: fila['total']
        for fila in Lote.objects.filter(producto=producto, sede__in=sedes)
        .values('sede')
        .annotate(total=Sum('cantidad_actual'))
    }
    asignaciones = {a.sede_id: a for a in ProductoSede.objects.filter(producto=producto)}
    historial = (
        PrecioProducto.objects.filter(producto=producto)
        .select_related('tipo_cliente', 'sede')
        .order_by('-vigente_desde')[:8]
    )
    return {
        'id': str(producto.id),
        'nombre': producto.nombre,
        'categoria': str(producto.categoria_id),
        'marca': str(producto.marca_id) if producto.marca_id else None,
        'descripcion': producto.descripcion,
        'codigo_barras': producto.codigo_barras,
        'fraccionado': producto.tipo_venta == 'fraccionado',
        'unidad_medida': producto.unidad_medida,
        'producto_base': str(producto.producto_base_id) if producto.producto_base_id else None,
        'contenido_neto': numero(producto.contenido_neto) if producto.contenido_neto is not None else None,
        'unidad_contenido': producto.unidad_contenido,
        'stock_minimo': numero(producto.stock_minimo),
        'activo': producto.activo,
        'precio_detal': dinero(precios[(producto.id, TipoCliente.DETAL)].precio)
        if (producto.id, TipoCliente.DETAL) in precios
        else None,
        'precio_mayorista': dinero(precios[(producto.id, TipoCliente.MAYORISTA)].precio)
        if (producto.id, TipoCliente.MAYORISTA) in precios
        else None,
        'sedes': [
            {
                'id': str(sede.id),
                'nombre': sede.nombre,
                'disponible': bool(asignaciones.get(sede.id) and asignaciones[sede.id].disponible),
                'stock': numero(stock.get(sede.id) or 0),
            }
            for sede in sedes
        ],
        'unidad': unidad_corta(producto),
        'proveedor': ultimos_proveedores([producto]).get(producto.id),
        'presentaciones': [p.nombre for p in producto.presentaciones.all()],
        'historial_precios': [
            {
                'tipo': p.tipo_cliente.nombre,
                'sede': p.sede.nombre if p.sede else None,
                'precio': dinero(p.precio),
                'moneda': p.moneda,
                'desde': p.vigente_desde,
            }
            for p in historial
        ],
    }


def errores_de(exc):
    """ValidationError -> {'detalle': texto general, 'campos': {campo: texto}}."""
    if hasattr(exc, 'message_dict'):
        campos = {campo: ' '.join(mensajes) for campo, mensajes in exc.message_dict.items()}
        general = campos.pop('__all__', None)
        return {'detalle': general or 'Revisa los campos marcados.', 'campos': campos}
    return {'detalle': ' '.join(exc.messages), 'campos': {}}


def guardar(datos, sedes, producto=None):
    try:
        # Solo se tocan las sedes que el usuario ve: las demás quedan como estaban.
        producto = guardar_producto(datos, producto, sedes_editables=sedes)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    return Response(
        detalle(producto, sedes), status=status.HTTP_200_OK if datos.get('id') else status.HTTP_201_CREATED
    )


@api_view(['GET', 'PUT', 'DELETE'])
def producto(request, pk):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    if request.method in ('PUT', 'DELETE'):
        denegado = exigir_editar_catalogo(request.user)
        if denegado:
            return denegado
    sedes = sedes_del_usuario(request.user)
    item = Producto.objects.filter(pk=pk).first()
    if item is None:
        return error('El producto no existe.', status.HTTP_404_NOT_FOUND)
    if request.method == 'PUT':
        return guardar({**request.data, 'id': str(pk)}, sedes, item)
    if request.method == 'DELETE':
        try:
            eliminar_producto(item)
        except ValidationError as exc:
            return Response(errores_de(exc), status=status.HTTP_409_CONFLICT)
        return Response(status=status.HTTP_204_NO_CONTENT)
    return Response(detalle(item, sedes))
