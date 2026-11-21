"""API de lotes y vencimientos en el panel (maqueta mockup-admin-lotes.html).

Los lotes son de cada sede: el administrador y el gerente ven y reciben
mercancía solo en las sedes a las que tienen acceso (HU3)."""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db.models import Count, F, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from catalogo.models import Producto, ProductoSede, TipoCliente
from inventario.models import Lote
from inventario.servicios import consumo_teorico, registrar_entrada, registrar_fraccionamiento
from proveedores.models import Proveedor
from .panel import DIAS_ALERTA_VENCIMIENTO, bajo_stock
from .permisos import datos_sedes, exigir_panel, sedes_visibles
from .productos import errores_de, precios_generales, ultimos_proveedores, unidad_corta
from .views import dinero, error, numero

ORDEN_FEFO = (F('fecha_vencimiento').asc(nulls_last=True), 'fecha_ingreso')
# Lotes agotados que se muestran de un producto, como historial.
AGOTADOS_VISIBLES = 10
# Lotes con stock que se muestran en la vista general (sin producto elegido).
LOTES_GENERALES = 60
SUGERIDOS = 10


def por_id(consulta, valor):
    """El objeto con ese id, o None si no existe o el id no es un UUID."""
    if not valor:
        return None
    try:
        return consulta.filter(pk=valor).first()
    except ValidationError:
        return None


def estado(lote, hoy):
    if lote.cantidad_actual <= 0:
        return 'agotado'
    if lote.fecha_vencimiento is None:
        return 'activo'
    if lote.fecha_vencimiento < hoy:
        return 'vencido'
    if lote.fecha_vencimiento <= hoy + timedelta(days=DIAS_ALERTA_VENCIMIENTO):
        return 'por_vencer'
    return 'activo'


def filas(lotes, hoy):
    """Filas de la tabla. El primer lote con stock de cada producto en cada
    sede es el que el POS consume primero (FEFO)."""
    vistos = set()
    resultado = []
    for lote in lotes:
        clave = (lote.producto_id, lote.sede_id)
        fefo = lote.cantidad_actual > 0 and clave not in vistos
        if fefo:
            vistos.add(clave)
        resultado.append(
            {
                'id': str(lote.id),
                'numero': lote.numero_lote,
                'producto_id': str(lote.producto_id),
                'producto': lote.producto.nombre,
                'sede': lote.sede.nombre,
                'sede_id': str(lote.sede_id),
                'proveedor': lote.proveedor.nombre if lote.proveedor else None,
                'fecha_ingreso': lote.fecha_ingreso,
                'fecha_vencimiento': lote.fecha_vencimiento,
                'dias': (lote.fecha_vencimiento - hoy).days if lote.fecha_vencimiento else None,
                'cantidad_inicial': numero(lote.cantidad_inicial),
                'cantidad_actual': numero(lote.cantidad_actual),
                'unidad': unidad_corta(lote.producto),
                'costo_unitario': numero(lote.costo_unitario),
                'estado': estado(lote, hoy),
                'fefo': fefo,
            }
        )
    return resultado


def estadisticas(lotes, hoy):
    con_stock = lotes.filter(cantidad_actual__gt=0)
    limite = hoy + timedelta(days=DIAS_ALERTA_VENCIMIENTO)
    return con_stock.aggregate(
        activos=Count('id'),
        por_vencer=Count('id', filter=Q(fecha_vencimiento__gte=hoy, fecha_vencimiento__lte=limite)),
        vencidos=Count('id', filter=Q(fecha_vencimiento__lt=hoy)),
        stock=Sum('cantidad_actual'),
    )


def sugeridos(sedes, hoy):
    """Productos que conviene revisar: con lotes por vencer o vencidos, y
    luego los de bajo stock (para reponer)."""
    lista = {}
    por_vencer = (
        Lote.objects.filter(
            sede__in=sedes,
            cantidad_actual__gt=0,
            fecha_vencimiento__lte=hoy + timedelta(days=DIAS_ALERTA_VENCIMIENTO),
        )
        .select_related('producto')
        .order_by('fecha_vencimiento')
    )
    for lote in por_vencer:
        motivo = 'vencido' if lote.fecha_vencimiento < hoy else 'por_vencer'
        lista.setdefault(str(lote.producto_id), {'nombre': lote.producto.nombre, 'motivo': motivo})
    for alerta in bajo_stock(sedes):
        lista.setdefault(alerta['producto_id'], {'nombre': alerta['producto'], 'motivo': 'bajo_stock'})
    return [{'id': pk, **datos} for pk, datos in list(lista.items())[:SUGERIDOS]]


def datos_producto(producto, sedes, hoy):
    precios = precios_generales([producto])
    tipo = TipoCliente.MAYORISTA if producto.tipo_venta == 'fraccionado' else TipoCliente.DETAL
    precio = precios.get((producto.id, tipo)) or precios.get((producto.id, TipoCliente.DETAL))
    lotes = Lote.objects.filter(producto=producto, sede__in=sedes)
    resumen = estadisticas(lotes, hoy)
    habilitadas = ProductoSede.objects.filter(producto=producto, sede__in=sedes).values_list('sede', flat=True)
    presentaciones = []
    if producto.producto_base_id is None:
        for p in producto.presentaciones.filter(activo=True, contenido_neto__isnull=False).order_by('contenido_neto'):
            presentaciones.append(
                {
                    'id': str(p.id),
                    'nombre': p.nombre,
                    'contenido': f'{numero(p.contenido_neto)} {p.unidad_contenido}',
                    # Cuánto del producto base lleva cada unidad (para la vista previa).
                    'consumo_unitario': numero(consumo_teorico(p, producto, 1)),
                    'sedes_habilitadas': [
                        str(pk)
                        for pk in ProductoSede.objects.filter(producto=p, sede__in=sedes).values_list('sede', flat=True)
                    ],
                }
            )
    return {
        'id': str(producto.id),
        'nombre': producto.nombre,
        'categoria': str(producto.categoria),
        'tipo_venta': producto.tipo_venta,
        'unidad': unidad_corta(producto),
        'precio': dinero(precio.precio) if precio else None,
        'proveedor': ultimos_proveedores([producto]).get(producto.id),
        'activo': producto.activo,
        'sedes_habilitadas': [str(pk) for pk in habilitadas],
        # Presentaciones en las que se puede fraccionar (HU10); vacío si no aplica.
        'presentaciones': presentaciones,
        'estadisticas': {
            'stock': numero(resumen['stock'] or 0),
            'activos': resumen['activos'],
            'por_vencer': resumen['por_vencer'],
            'vencidos': resumen['vencidos'],
        },
    }


def lotes_de_producto(producto, sedes):
    base = Lote.objects.filter(producto=producto, sede__in=sedes).select_related('producto', 'sede', 'proveedor')
    con_stock = list(base.filter(cantidad_actual__gt=0).order_by(*ORDEN_FEFO))
    agotados = list(base.filter(cantidad_actual=0).order_by('-fecha_ingreso')[:AGOTADOS_VISIBLES])
    return con_stock + agotados


@api_view(['GET', 'POST'])
def lotes(request):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    if request.method == 'POST':
        return recibir(request)

    sedes, sede, denegado = sedes_visibles(request)
    if denegado:
        return denegado
    hoy = timezone.localdate()

    producto = None
    if request.query_params.get('producto'):
        producto = por_id(
            Producto.objects.select_related('categoria__categoria_padre'), request.query_params['producto']
        )
        if producto is None:
            return error('El producto no existe.', status.HTTP_404_NOT_FOUND)

    if producto:
        lista = lotes_de_producto(producto, sedes)
    else:
        lista = list(
            Lote.objects.filter(sede__in=sedes, cantidad_actual__gt=0)
            .select_related('producto', 'sede', 'proveedor')
            .order_by(*ORDEN_FEFO)[:LOTES_GENERALES]
        )
    general = estadisticas(Lote.objects.filter(sede__in=sedes), hoy)
    return Response(
        {
            'hoy': hoy,
            'dias_alerta': DIAS_ALERTA_VENCIMIENTO,
            'sedes': datos_sedes(request.user.sedes_permitidas().filter(activa=True)),
            'sede': str(sede.id) if sede else None,
            'proveedores': [{'id': str(p.id), 'nombre': p.nombre} for p in Proveedor.objects.filter(activo=True)],
            'estadisticas': {
                'activos': general['activos'],
                'por_vencer': general['por_vencer'],
                'vencidos': general['vencidos'],
            },
            'sugeridos': sugeridos(sedes, hoy),
            'producto': datos_producto(producto, sedes, hoy) if producto else None,
            'lotes': filas(lista, hoy),
        }
    )


@api_view(['GET'])
def buscar_productos(request):
    """Buscador del selector de producto: los primeros que coinciden."""
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    texto = (request.query_params.get('q') or '').strip()
    if not texto:
        return Response({'productos': []})
    encontrados = Producto.objects.filter(
        Q(nombre__icontains=texto) | Q(codigo_barras__icontains=texto) | Q(marca__nombre__icontains=texto)
    ).order_by('nombre')[:12]
    return Response(
        {'productos': [{'id': str(p.id), 'nombre': p.nombre, 'unidad': unidad_corta(p)} for p in encontrados]}
    )


def recibir(request):
    datos = request.data
    sede = por_id(request.user.sedes_permitidas().filter(activa=True), datos.get('sede'))
    producto = por_id(Producto.objects.all(), datos.get('producto'))
    campos = {}
    if sede is None:
        campos['sede'] = 'Elige una de tus sedes.'
    if producto is None:
        campos['producto'] = 'Elige un producto.'
    if campos:
        return Response({'detalle': 'Revisa los campos marcados.', 'campos': campos}, status=status.HTTP_400_BAD_REQUEST)
    try:
        lote = registrar_entrada(producto=producto, sede=sede, usuario=request.user, datos=datos)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    lote = Lote.objects.select_related('producto', 'sede', 'proveedor').get(pk=lote.pk)
    return Response(filas([lote], timezone.localdate())[0], status=status.HTTP_201_CREATED)


@api_view(['POST'])
def fraccionar(request, pk):
    """Reempaque de un lote de las sedes del usuario en una presentación."""
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    sedes = request.user.sedes_permitidas().filter(activa=True)
    lote = Lote.objects.filter(pk=pk, sede__in=sedes).select_related('producto', 'sede').first()
    if lote is None:
        return error('Ese lote no existe o no es de tus sedes.', status.HTTP_404_NOT_FOUND)
    presentacion = por_id(Producto.objects.all(), request.data.get('presentacion'))
    if presentacion is None:
        return Response(
            {'detalle': 'Revisa los campos marcados.', 'campos': {'presentacion': 'Elige una presentación.'}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    try:
        hecho = registrar_fraccionamiento(
            lote_origen=lote, presentacion=presentacion, usuario=request.user, datos=request.data
        )
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    resultante = Lote.objects.select_related('producto', 'sede', 'proveedor').get(pk=hecho.lote_resultante_id)
    return Response(
        {
            'consumido': numero(hecho.cantidad_origen_consumida),
            'unidad_origen': unidad_corta(lote.producto),
            'lote': filas([resultante], timezone.localdate())[0],
        },
        status=status.HTTP_201_CREATED,
    )
