"""Páginas beta, sin diseño, para revisar los datos de la base mientras se
construye el frontend real. Pasan por el mismo login y aislamiento por
empresa que el resto del sistema: cada usuario ve solo lo de su empresa."""

from datetime import date

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404, render

from caja.models import Caja, TasaCambio, TurnoCaja
from caja.servicios import montos_esperados
from catalogo.models import CategoriaProducto, Marca, Producto, ProductoSede, TipoCliente
from clientes.models import Cliente
from inventario.models import Lote, MovimientoInventario, TipoMovimiento
from ventas.models import Venta
from proveedores.models import Proveedor
from tenants.models import PersonalizacionMarca, Sede, Suscripcion, Tenant
from usuarios.models import Rol, Usuario


def sede_elegida(request):
    """La sede del filtro ?sede=<id> (vacío = todas)."""
    sede_id = request.GET.get('sede')
    return Sede.objects.filter(pk=sede_id).first() if sede_id else None


def stock_en(producto, sede=None):
    lotes = producto.lotes.all() if sede is None else producto.lotes.filter(sede=sede)
    return lotes.aggregate(total=Sum('cantidad_actual'))['total'] or 0


@login_required
def inicio(request):
    usuario = request.user
    return render(
        request,
        'beta/inicio.html',
        {
            'empresa': usuario.tenant,
            'sedes_usuario': usuario.sedes_permitidas(),
        },
    )


@login_required
def empresa(request):
    sedes = Sede.objects.annotate(
        productos_disponibles=Count('productos', filter=Q(productos__disponible=True), distinct=True),
        lotes_count=Count('lotes', distinct=True),
        personal=Count('asignaciones_usuario', distinct=True),
    )
    return render(
        request,
        'beta/empresa.html',
        {
            'empresas': Tenant.objects.all(),
            'personalizaciones': PersonalizacionMarca.objects.select_related('tenant'),
            'suscripciones': Suscripcion.objects.select_related('tenant'),
            'sedes': sedes,
        },
    )


@login_required
def categorias(request):
    principales = (
        CategoriaProducto.objects.filter(categoria_padre__isnull=True)
        .annotate(productos_directos=Count('productos'))
        .prefetch_related('subcategorias')
    )
    arbol = [
        (
            categoria,
            [(sub, sub.productos.count()) for sub in categoria.subcategorias.all()],
            Producto.objects.de_categoria(categoria).count(),
        )
        for categoria in principales
    ]
    return render(request, 'beta/categorias.html', {'arbol': arbol})


@login_required
def marcas(request):
    lista = Marca.objects.annotate(productos_count=Count('productos'))
    return render(request, 'beta/marcas.html', {'marcas': lista})


@login_required
def productos(request):
    sede = sede_elegida(request)
    queryset = Producto.objects.select_related(
        'categoria__categoria_padre', 'marca', 'producto_base'
    )
    categoria = CategoriaProducto.objects.filter(pk=request.GET.get('categoria') or None).first()
    if categoria:
        queryset = queryset.de_categoria(categoria)
    marca = Marca.objects.filter(pk=request.GET.get('marca') or None).first()
    if marca:
        queryset = queryset.filter(marca=marca)
    if sede:
        queryset = queryset.disponibles_en(sede)
    busqueda = request.GET.get('q', '').strip()
    if busqueda:
        queryset = queryset.filter(nombre__icontains=busqueda)

    detal = TipoCliente.objects.get(nombre=TipoCliente.DETAL)
    mayor = TipoCliente.objects.get(nombre=TipoCliente.MAYORISTA)
    filas = []
    for producto in queryset:
        precio_detal = producto.precio_vigente(detal, sede)
        precio_mayor = producto.precio_vigente(mayor, sede)
        filas.append(
            {
                'producto': producto,
                'detal': precio_detal,
                'mayor': precio_mayor,
                'stock': stock_en(producto, sede),
            }
        )
    return render(
        request,
        'beta/productos.html',
        {
            'filas': filas,
            'sede': sede,
            'sedes': Sede.objects.all(),
            'categorias': CategoriaProducto.objects.select_related('categoria_padre'),
            'marcas': Marca.objects.all(),
            'categoria': categoria,
            'marca': marca,
            'busqueda': busqueda,
        },
    )


@login_required
def producto(request, pk):
    item = get_object_or_404(
        Producto.objects.select_related('categoria__categoria_padre', 'marca', 'producto_base'), pk=pk
    )
    return render(
        request,
        'beta/producto.html',
        {
            'p': item,
            'presentaciones': item.presentaciones.all(),
            'precios': item.precios.select_related('tipo_cliente', 'sede').order_by(
                'tipo_cliente__nombre', 'sede__nombre', '-vigente_desde'
            ),
            'en_sedes': item.en_sedes.select_related('sede'),
            'lotes': item.lotes.select_related('sede', 'proveedor').order_by('sede__nombre', 'fecha_vencimiento'),
            'stock_por_sede': [(sede, stock_en(item, sede)) for sede in Sede.objects.all()],
        },
    )


@login_required
def inventario(request):
    sede = sede_elegida(request)
    lotes = Lote.objects.select_related('producto', 'sede', 'proveedor').order_by(
        'fecha_vencimiento', 'producto__nombre'
    )
    asignaciones = ProductoSede.objects.select_related('producto', 'sede').filter(disponible=True)
    if sede:
        lotes = lotes.filter(sede=sede)
        asignaciones = asignaciones.filter(sede=sede)
    hoy = date.today()
    filas = [
        {
            'lote': lote,
            'dias': (lote.fecha_vencimiento - hoy).days if lote.fecha_vencimiento else None,
        }
        for lote in lotes
    ]
    bajo_minimo = []
    for asignacion in asignaciones:
        stock = stock_en(asignacion.producto, asignacion.sede)
        if stock < asignacion.stock_minimo_efectivo:
            bajo_minimo.append((asignacion, stock))
    return render(
        request,
        'beta/inventario.html',
        {'filas': filas, 'bajo_minimo': bajo_minimo, 'sede': sede, 'sedes': Sede.objects.all()},
    )


@login_required
def movimientos(request):
    sede = sede_elegida(request)
    lista = MovimientoInventario.objects.select_related('lote__producto', 'lote__sede', 'usuario').order_by(
        '-fecha'
    )
    tipo = request.GET.get('tipo')
    if tipo:
        lista = lista.filter(tipo_movimiento=tipo)
    if sede:
        lista = lista.filter(lote__sede=sede)
    return render(
        request,
        'beta/movimientos.html',
        {
            'movimientos': lista[:300],
            'tipos': TipoMovimiento.choices,
            'tipo': tipo,
            'sede': sede,
            'sedes': Sede.objects.all(),
        },
    )


@login_required
def proveedores(request):
    lista = Proveedor.objects.annotate(lotes_count=Count('lotes'))
    return render(request, 'beta/proveedores.html', {'proveedores': lista})


@login_required
def usuarios(request):
    lista = Usuario.objects.select_related('rol', 'tenant').prefetch_related('sedes', 'groups')
    return render(request, 'beta/usuarios.html', {'usuarios': lista})


@login_required
def clientes(request):
    lista = Cliente.objects.select_related('tipo_cliente').annotate(
        ventas_count=Count('ventas'), comprado=Sum('ventas__total')
    )
    return render(request, 'beta/clientes.html', {'clientes': lista})


@login_required
def caja(request):
    sede = sede_elegida(request)
    tasas = TasaCambio.objects.select_related('sede', 'usuario')
    cajas = Caja.objects.select_related('sede')
    turnos = TurnoCaja.objects.select_related('caja__sede', 'usuario').prefetch_related('detalles')
    if sede:
        tasas, cajas, turnos = tasas.filter(sede=sede), cajas.filter(sede=sede), turnos.filter(caja__sede=sede)
    vigentes = [(s, TasaCambio.vigente(s)) for s in ([sede] if sede else Sede.objects.all())]
    turnos_con_esperado = [
        (turno, montos_esperados(turno) if turno.estado == TurnoCaja.Estado.ABIERTO else None)
        for turno in turnos
    ]
    return render(
        request,
        'beta/caja.html',
        {
            'vigentes': vigentes,
            'tasas': tasas,
            'cajas': cajas,
            'turnos': turnos_con_esperado,
            'sede': sede,
            'sedes': Sede.objects.all(),
        },
    )


@login_required
def ventas(request):
    sede = sede_elegida(request)
    lista = Venta.objects.select_related('sede', 'cliente', 'tipo_cliente', 'usuario', 'turno_caja__caja')
    if sede:
        lista = lista.filter(sede=sede)
    return render(request, 'beta/ventas.html', {'ventas': lista, 'sede': sede, 'sedes': Sede.objects.all()})


@login_required
def venta(request, pk):
    item = get_object_or_404(
        Venta.objects.select_related('sede', 'cliente', 'tipo_cliente', 'usuario', 'turno_caja__caja'), pk=pk
    )
    return render(
        request,
        'beta/venta.html',
        {
            'v': item,
            'detalles': item.detalles.select_related('producto', 'lote'),
            'pagos': item.pagos.select_related('validado_por'),
            'movimientos': item.movimientos_inventario.select_related('lote__producto'),
        },
    )


@login_required
def catalogos_globales(request):
    return render(
        request,
        'beta/globales.html',
        {'roles': Rol.objects.all(), 'tipos_cliente': TipoCliente.objects.all()},
    )
