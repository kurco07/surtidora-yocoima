"""API de compras del panel (maqueta mockup-admin-compras.html).

- El gerente y el administrador crean órdenes para sus sedes; solo el
  administrador las aprueba o rechaza.
- Al recibir una orden aprobada se crean los lotes (el stock sube).
- Sugerencias de reposición por reglas (stock, consumo de las últimas 4
  semanas y días para agotarse). Las de IA llegan en la Fase 6 (HU22)."""

import math
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from catalogo.models import Producto, ProductoSede
from inventario.models import Lote
from proveedores import servicios
from proveedores.models import OrdenCompra, Proveedor
from ventas.models import DetalleVenta
from .lotes import por_id
from .panel import inicio_del_dia, ventas_validas
from .permisos import datos_sedes, exigir_panel, puede_editar_catalogo, sedes_visibles
from .productos import errores_de, unidad_corta
from .views import dinero, error, numero

E = OrdenCompra.Estado
DIAS_CONSUMO = 28
SEMANAS_DE_COBERTURA = 2
MAXIMO_SUGERENCIAS = 8

GRUPOS = {
    'borrador': [E.BORRADOR],
    'pendiente': [E.PENDIENTE],
    'aprobada': [E.APROBADA],
    'rechazada': [E.RECHAZADA],
    'recibida': [E.RECIBIDA],
    'cancelada': [E.CANCELADA],
}


def es_admin(usuario):
    return puede_editar_catalogo(usuario)


def acciones(orden, usuario):
    """Botones del detalle según estado y rol: solo el administrador aprueba."""
    admin = es_admin(usuario)
    propia = orden.solicitada_por_id == usuario.id
    disponibles = []
    if orden.estado == E.BORRADOR:
        if admin:
            disponibles.append('aprobar')
        else:
            disponibles.append('enviar')
        if admin or propia:
            disponibles += ['editar', 'cancelar']
    elif orden.estado == E.PENDIENTE:
        if admin:
            disponibles += ['aprobar', 'rechazar']
        if admin or propia:
            disponibles.append('cancelar')
    elif orden.estado == E.APROBADA:
        disponibles.append('recibir')
        if admin:
            disponibles.append('cancelar')
    return disponibles


def fila(orden):
    return {
        'id': str(orden.id),
        'codigo': orden.codigo,
        'proveedor': orden.proveedor.nombre,
        'sede': orden.sede.nombre,
        'productos': orden.lineas,
        'total': dinero(orden.total),
        'estado': orden.estado,
        'estado_texto': orden.get_estado_display(),
        'fecha': orden.fecha,
    }


def detalle(orden, usuario):
    lineas = orden.detalles.select_related('producto').order_by('producto__nombre')
    orden.lineas = lineas.count()
    return {
        **fila(orden),
        'proveedor_id': str(orden.proveedor_id),
        'sede_id': str(orden.sede_id),
        'entrega_estimada': orden.proveedor.entrega_estimada,
        'forma_pago': orden.proveedor.forma_pago,
        'solicitada_por': orden.solicitada_por.nombre,
        'revisada_por': orden.revisada_por.nombre if orden.revisada_por else None,
        'recibida_por': orden.recibida_por.nombre if orden.recibida_por else None,
        'fecha_recepcion': orden.fecha_recepcion,
        'nota': orden.nota,
        'comentario_revision': orden.comentario_revision,
        'lineas': [
            {
                'id': str(d.id),
                'producto_id': str(d.producto_id),
                'nombre': d.producto.nombre,
                'tipo_venta': d.producto.tipo_venta,
                'unidad': unidad_corta(d.producto),
                'cantidad': numero(d.cantidad),
                'costo_unitario': numero(d.costo_unitario),
                'subtotal': dinero(d.subtotal),
                'cantidad_recibida': numero(d.cantidad_recibida) if d.cantidad_recibida is not None else None,
            }
            for d in lineas
        ],
        'acciones': acciones(orden, usuario),
    }


def ultimo_lote(producto, sede=None, proveedor=None):
    """El último lote comprado (con proveedor): los que salen de un
    fraccionamiento no tienen proveedor ni sirven de referencia de compra."""
    lotes = Lote.objects.filter(producto=producto, proveedor__isnull=False)
    if proveedor is not None:
        lotes = lotes.filter(proveedor=proveedor)
    if sede is not None:
        lotes = lotes.filter(sede=sede)
    return lotes.select_related('proveedor').order_by('-fecha_ingreso', '-id').first()


def sugerencias(sedes, hoy):
    """Productos que conviene reponer en cada sede: los que están bajo su
    mínimo o se agotan en menos de 2 semanas al ritmo de venta actual. No
    incluye presentaciones: esas se reponen fraccionando el producto base."""
    desde = inicio_del_dia(hoy - timedelta(days=DIAS_CONSUMO))
    vendido = defaultdict(Decimal)
    for fila_venta in (
        DetalleVenta.objects.filter(venta__in=ventas_validas(sedes), venta__fecha__gte=desde)
        .values('producto', 'venta__sede')
        .annotate(total=Sum('cantidad'))
    ):
        vendido[(fila_venta['producto'], fila_venta['venta__sede'])] = fila_venta['total']
    stock = defaultdict(Decimal)
    for fila_stock in Lote.objects.filter(sede__in=sedes).values('producto', 'sede').annotate(total=Sum('cantidad_actual')):
        stock[(fila_stock['producto'], fila_stock['sede'])] = fila_stock['total']

    resultado = []
    # Las presentaciones (bolsas armadas de un saco) no se compran: se fraccionan.
    asignaciones = ProductoSede.objects.filter(
        sede__in=sedes, disponible=True, producto__activo=True, producto__producto_base__isnull=True
    ).select_related('producto', 'sede')
    for asignacion in asignaciones:
        clave = (asignacion.producto_id, asignacion.sede_id)
        hay = stock[clave]
        diario = vendido[clave] / DIAS_CONSUMO
        minimo = asignacion.stock_minimo_efectivo or Decimal(0)
        dias = (hay / diario) if diario > 0 else None
        if not ((minimo and hay < minimo) or (dias is not None and dias < 14)):
            continue
        objetivo = max(diario * 7 * SEMANAS_DE_COBERTURA, minimo * 2)
        cantidad = objetivo - hay
        if cantidad <= 0:
            continue
        producto = asignacion.producto
        cantidad = (
            Decimal(math.ceil(cantidad))
            if producto.tipo_venta == 'unidad'
            else Decimal(math.ceil(cantidad * 10)) / 10
        )
        lote = ultimo_lote(producto, asignacion.sede) or ultimo_lote(producto)
        proveedor = lote.proveedor if lote and lote.proveedor and lote.proveedor.activo else None
        costo = lote.costo_unitario if lote else None
        if hay <= 0 or (dias is not None and dias <= 3):
            prioridad = 'urgente'
        elif dias is not None and dias <= 7:
            prioridad = 'pronto'
        else:
            prioridad = 'programada'
        resultado.append(
            {
                'producto_id': str(producto.id),
                'producto': producto.nombre,
                'unidad': unidad_corta(producto),
                'sede_id': str(asignacion.sede_id),
                'sede': asignacion.sede.nombre,
                'stock': numero(hay),
                'minimo': numero(minimo),
                'consumo_semanal': numero((diario * 7).quantize(Decimal('0.1'))),
                'dias': int(dias) if dias is not None else None,
                'cantidad': numero(cantidad),
                'proveedor_id': str(proveedor.id) if proveedor else None,
                'proveedor': proveedor.nombre if proveedor else None,
                'costo_unitario': numero(costo) if costo is not None else None,
                'total_estimado': dinero(cantidad * costo) if costo is not None else None,
                'prioridad': prioridad,
            }
        )
    orden = {'urgente': 0, 'pronto': 1, 'programada': 2}
    resultado.sort(key=lambda s: (orden[s['prioridad']], s['dias'] if s['dias'] is not None else 0))
    return resultado[:MAXIMO_SUGERENCIAS]


@api_view(['GET', 'POST'])
def compras(request):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    sedes_usuario = request.user.sedes_permitidas().filter(activa=True)
    if request.method == 'POST':
        try:
            orden = servicios.guardar_orden(request.data, request.user, sedes_usuario)
        except ValidationError as exc:
            return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
        return Response(detalle(orden, request.user), status=status.HTTP_201_CREATED)

    sedes, sede, denegado = sedes_visibles(request)
    if denegado:
        return denegado
    hoy = timezone.localdate()
    ordenes = OrdenCompra.objects.filter(sede__in=sedes)
    del_mes = ordenes.filter(fecha__gte=inicio_del_dia(hoy.replace(day=1)))
    resumen = del_mes.aggregate(
        cantidad=Count('id'),
        comprometido=Sum('total', filter=Q(estado__in=[E.PENDIENTE, E.APROBADA, E.RECIBIDA])),
    )
    grupo = request.query_params.get('estado') or 'todas'
    lista = ordenes.filter(estado__in=GRUPOS[grupo]) if grupo in GRUPOS else ordenes
    lista = lista.select_related('proveedor', 'sede').annotate(lineas=Count('detalles')).order_by('-fecha')[:100]
    return Response(
        {
            'sedes': datos_sedes(sedes_usuario),
            'sede': str(sede.id) if sede else None,
            'estado': grupo,
            'puede_aprobar': es_admin(request.user),
            'estadisticas': {
                'ordenes_mes': resumen['cantidad'],
                'comprometido_mes': dinero(resumen['comprometido'] or 0),
                'pendientes': ordenes.filter(estado=E.PENDIENTE).count(),
            },
            'proveedores': [
                {'id': str(p.id), 'nombre': p.nombre, 'entrega_estimada': p.entrega_estimada}
                for p in Proveedor.objects.filter(activo=True)
            ],
            'sugerencias': sugerencias(sedes, hoy),
            'ordenes': [fila(o) for o in lista],
        }
    )


def buscar(request, pk):
    return por_id(
        OrdenCompra.objects.filter(sede__in=request.user.sedes_permitidas()).select_related(
            'proveedor', 'sede', 'solicitada_por', 'revisada_por', 'recibida_por'
        ),
        pk,
    )


@api_view(['GET', 'PUT'])
def orden(request, pk):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    item = buscar(request, pk)
    if item is None:
        return error('Esa orden no existe o no es de tus sedes.', status.HTTP_404_NOT_FOUND)
    if request.method == 'PUT':
        if 'editar' not in acciones(item, request.user):
            return error('Esta orden ya no se puede editar.', status.HTTP_409_CONFLICT)
        try:
            item = servicios.guardar_orden(
                request.data, request.user, request.user.sedes_permitidas().filter(activa=True), item
            )
        except ValidationError as exc:
            return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
        item = buscar(request, pk)
    return Response(detalle(item, request.user))


@api_view(['POST'])
def accion(request, pk):
    """{accion: enviar|aprobar|rechazar|cancelar, comentario}"""
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    item = buscar(request, pk)
    if item is None:
        return error('Esa orden no existe o no es de tus sedes.', status.HTTP_404_NOT_FOUND)
    que = request.data.get('accion')
    if que not in acciones(item, request.user) or que in ('editar', 'recibir'):
        return error('Esa acción no está disponible para ti en esta orden.', status.HTTP_409_CONFLICT)
    comentario = request.data.get('comentario')
    try:
        if que == 'enviar':
            servicios.enviar(item)
        elif que == 'aprobar':
            servicios.aprobar(item, request.user, comentario)
        elif que == 'rechazar':
            servicios.rechazar(item, request.user, comentario)
        else:
            servicios.cancelar(item)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    return Response(detalle(buscar(request, pk), request.user))


@api_view(['POST'])
def recibir(request, pk):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    item = buscar(request, pk)
    if item is None:
        return error('Esa orden no existe o no es de tus sedes.', status.HTTP_404_NOT_FOUND)
    try:
        servicios.recibir(item, request.user, request.data)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    return Response(detalle(buscar(request, pk), request.user))


@api_view(['GET'])
def productos(request):
    """Buscador del formulario: productos con el último costo pagado (a ese
    proveedor si se indica)."""
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    texto = (request.query_params.get('q') or '').strip()
    if not texto:
        return Response({'productos': []})
    proveedor = por_id(Proveedor.objects.all(), request.query_params.get('proveedor'))
    encontrados = Producto.objects.filter(activo=True).filter(
        Q(nombre__icontains=texto) | Q(codigo_barras__icontains=texto) | Q(marca__nombre__icontains=texto)
    ).order_by('nombre')[:12]
    resultado = []
    for producto in encontrados:
        lote = (proveedor and ultimo_lote(producto, proveedor=proveedor)) or ultimo_lote(producto)
        resultado.append(
            {
                'id': str(producto.id),
                'nombre': producto.nombre,
                'tipo_venta': producto.tipo_venta,
                'unidad': unidad_corta(producto),
                'ultimo_costo': numero(lote.costo_unitario) if lote else None,
            }
        )
    return Response({'productos': resultado})
