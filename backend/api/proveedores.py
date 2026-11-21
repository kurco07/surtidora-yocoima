"""API de proveedores del panel (maqueta mockup-admin-proveedores.html).

El administrador los crea, edita y elimina; el gerente los consulta. Los
productos que suministra cada uno salen de los lotes recibidos de él."""

from django.core.exceptions import ValidationError
from django.db.models import Count
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from catalogo.models import CategoriaProducto
from inventario.models import Lote
from proveedores.models import Proveedor
from proveedores.servicios import eliminar_proveedor, guardar_proveedor
from .lotes import por_id
from .permisos import exigir_editar_catalogo, exigir_panel, puede_editar_catalogo
from .productos import errores_de
from .views import error


def productos_de(proveedor):
    return list(
        Lote.objects.filter(proveedor=proveedor).values_list('producto__nombre', flat=True).distinct().order_by('producto__nombre')
    )


def detalle(proveedor):
    return {
        'id': str(proveedor.id),
        'nombre': proveedor.nombre,
        'rif': proveedor.rif,
        'telefono': proveedor.telefono,
        'email': proveedor.email,
        'direccion': proveedor.direccion,
        'categoria_principal': str(proveedor.categoria_principal_id) if proveedor.categoria_principal_id else '',
        'entrega_estimada': proveedor.entrega_estimada,
        'forma_pago': proveedor.forma_pago,
        'nota': proveedor.nota,
        'activo': proveedor.activo,
        'productos': productos_de(proveedor),
        'ordenes': proveedor.ordenes.count(),
    }


@api_view(['GET', 'POST'])
def proveedores(request):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    if request.method == 'POST':
        denegado = exigir_editar_catalogo(request.user)
        if denegado:
            return denegado
        try:
            proveedor = guardar_proveedor(request.data)
        except ValidationError as exc:
            return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
        return Response(detalle(proveedor), status=status.HTTP_201_CREATED)

    lista = Proveedor.objects.select_related('categoria_principal').annotate(
        productos=Count('lotes__producto', distinct=True)
    )
    categoria = request.query_params.get('categoria')
    if categoria:
        lista = lista.filter(categoria_principal_id=categoria)
    principales = CategoriaProducto.objects.filter(categoria_padre__isnull=True).order_by('nombre')
    todos = Proveedor.objects.all()
    return Response(
        {
            'puede_editar': puede_editar_catalogo(request.user),
            'estadisticas': {
                'total': todos.count(),
                'productos': Lote.objects.filter(proveedor__isnull=False).values('producto').distinct().count(),
                'inactivos': todos.filter(activo=False).count(),
            },
            'categorias': [{'id': str(c.id), 'nombre': c.nombre} for c in principales],
            'proveedores': [
                {
                    'id': str(p.id),
                    'nombre': p.nombre,
                    'categoria': p.categoria_principal.nombre if p.categoria_principal else None,
                    'telefono': p.telefono,
                    'entrega_estimada': p.entrega_estimada,
                    'productos': p.productos,
                    'activo': p.activo,
                }
                for p in lista.order_by('-activo', 'nombre')
            ],
        }
    )


@api_view(['GET', 'PUT', 'DELETE'])
def proveedor(request, pk):
    denegado = exigir_panel(request.user)
    if denegado:
        return denegado
    if request.method in ('PUT', 'DELETE'):
        denegado = exigir_editar_catalogo(request.user)
        if denegado:
            return denegado
    item = por_id(Proveedor.objects.all(), pk)
    if item is None:
        return error('Ese proveedor no existe.', status.HTTP_404_NOT_FOUND)
    try:
        if request.method == 'PUT':
            item = guardar_proveedor(request.data, item)
        elif request.method == 'DELETE':
            eliminar_proveedor(item)
            return Response(status=status.HTTP_204_NO_CONTENT)
    except ValidationError as exc:
        codigo = status.HTTP_409_CONFLICT if request.method == 'DELETE' else status.HTTP_400_BAD_REQUEST
        return Response(errores_de(exc), status=codigo)
    return Response(detalle(item))
