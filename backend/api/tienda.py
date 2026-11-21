"""API de la tienda online para clientes: cuenta y catálogo (HU14), carrito,
direcciones y pedidos con comprobante de pago (HU15, HU16).

La empresa sale de la URL (/api/tienda/<slug>/...), no de un usuario: la
tienda es pública. El cliente tiene su propia sesión, guardada en la sesión
de Django bajo una clave por empresa; no es un usuario del personal, así que
nunca entra al panel ni al POS."""

from functools import wraps

from django.core.exceptions import ValidationError
from django.http import FileResponse, Http404
from django.middleware.csrf import get_token
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from caja.models import MetodoPago
from catalogo.models import Producto, TipoCliente
from clientes.models import Cliente, DireccionCliente
from clientes.servicios import registrar_cliente
from tenants.contexto import usar_tenant
from tenants.models import PersonalizacionMarca, Sede, Tenant
from .lotes import por_id
from .productos import errores_de
from ventas.comprobantes import abrir_comprobante, guardar_comprobante
from ventas.models import Venta
from ventas.tienda import (
    MONEDA_METODO,
    configuracion,
    crear_pedido,
    metodos_disponibles,
    poner_en_carrito,
    quitar_de_carrito,
    resumen_carrito,
)
from .views import catalogo_de_sede, datos_tasa, dinero, error, numero


def clave_sesion(tenant):
    return f'tienda_cliente_{tenant.id}'


def cliente_de(request):
    """El cliente conectado en esta tienda, o None."""
    cliente_id = request.session.get(clave_sesion(request.tienda))
    if not cliente_id:
        return None
    return Cliente.objects.select_related('tipo_cliente').filter(pk=cliente_id, activo=True).first()


def tienda_por_slug(slug):
    """La empresa activa con ese slug. La tabla tenant tiene RLS y la tienda
    es anónima, así que se lee como plataforma solo para esta búsqueda; todo
    lo demás de la petición corre ya dentro de esa empresa."""
    with usar_tenant(None, plataforma=True):
        return Tenant.objects.filter(slug=slug, estado=Tenant.Estado.ACTIVO).first()


def vista_tienda(metodos):
    """Vista pública de una tienda: resuelve la empresa por su slug, la activa
    (RLS incluida) durante la petición y exige CSRF en lo que modifica."""

    def decorador(vista):
        @api_view(metodos)
        @authentication_classes([])
        @permission_classes([AllowAny])
        @wraps(vista)
        def envoltura(request, slug, *args, **kwargs):
            tenant = tienda_por_slug(slug)
            if tenant is None:
                raise Http404('Tienda no encontrada.')
            if request.method not in ('GET', 'HEAD', 'OPTIONS'):
                SessionAuthentication().enforce_csrf(request)
            with usar_tenant(tenant.id):
                request.tienda = tenant
                request.cliente = cliente_de(request)
                return vista(request, *args, **kwargs)

        return envoltura

    return decorador


def datos_cliente(cliente):
    if cliente is None:
        return None
    return {
        'id': str(cliente.id),
        'nombre': cliente.nombre,
        'email': cliente.email,
        'telefono': cliente.telefono,
        'tipo': cliente.tipo_cliente.nombre,
        'mayorista': cliente.tipo_cliente.nombre == TipoCliente.MAYORISTA,
    }


@vista_tienda(['GET'])
def inicio(request):
    """Datos de la tienda (nombre, sedes) y el cliente conectado. Deja la
    cookie CSRF que necesitan el registro y el inicio de sesión."""
    get_token(request)
    marca = PersonalizacionMarca.objects.filter(tenant=request.tienda).first()
    return Response(
        {
            'empresa': {
                'slug': request.tienda.slug,
                'nombre': marca.nombre_mostrado if marca else request.tienda.nombre,
            },
            'sedes': [
                {'id': str(s.id), 'nombre': s.nombre, 'tasa': datos_tasa(s)}
                for s in Sede.objects.filter(activa=True).order_by('nombre')
            ],
            'cliente': datos_cliente(request.cliente),
        }
    )


def iniciar_sesion(request, cliente):
    # Nueva clave de sesión al entrar: evita que alguien fije una sesión ajena.
    request.session.cycle_key()
    request.session[clave_sesion(request.tienda)] = str(cliente.id)


@vista_tienda(['POST'])
def registro(request):
    try:
        cliente = registrar_cliente(request.data)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    iniciar_sesion(request, cliente)
    return Response(datos_cliente(cliente), status=status.HTTP_201_CREATED)


@vista_tienda(['POST'])
def entrar(request):
    email = (request.data.get('email') or '').strip().lower()
    cliente = Cliente.objects.select_related('tipo_cliente').filter(email__iexact=email, activo=True).first()
    if cliente is None or not cliente.check_password(request.data.get('clave') or ''):
        return error('Correo o contraseña incorrectos.', status.HTTP_401_UNAUTHORIZED)
    iniciar_sesion(request, cliente)
    return Response(datos_cliente(cliente))


@vista_tienda(['POST'])
def salir(request):
    request.session.pop(clave_sesion(request.tienda), None)
    return Response({'ok': True})


@vista_tienda(['GET'])
def catalogo(request):
    """Productos de la sede elegida con el precio que le toca a quien mira:
    mayorista solo a clientes mayoristas; el resto ve el precio detal. Nunca
    se envía el precio que no le corresponde. Igual que en el POS, un
    producto sin precio de su tipo no se puede comprar y no se muestra."""
    sede = por_id(Sede.objects.filter(activa=True), request.query_params.get('sede'))
    if sede is None:
        return error('Elige una sede.')
    mayorista = bool(request.cliente and request.cliente.tipo_cliente.nombre == TipoCliente.MAYORISTA)
    datos = catalogo_de_sede(sede)

    def con_su_precio(producto):
        precio = producto['precio_mayorista'] if mayorista else producto['precio_detal']
        resultado = {k: v for k, v in producto.items() if k not in ('precio_detal', 'precio_mayorista')}
        resultado['precio'] = precio
        resultado['disponible'] = float(producto['stock']) > 0
        resultado['presentaciones'] = [con_su_precio(p) for p in producto['presentaciones']]
        return resultado

    def tiene_precio(producto):
        return producto['precio'] is not None or any(p['precio'] is not None for p in producto['presentaciones'])

    productos = [p for p in (con_su_precio(p) for p in datos['productos']) if tiene_precio(p)]
    return Response(
        {
            'sede': datos['sede'],
            'tasa': datos['tasa'],
            'categorias': datos['categorias'],
            'tipo_precio': TipoCliente.MAYORISTA if mayorista else TipoCliente.DETAL,
            'productos': productos,
        }
    )


# --- Carrito, direcciones y pedidos (requieren cuenta) -----------------------


def exigir_cliente(request):
    if request.cliente is None:
        return error('Entra a tu cuenta para comprar.', status.HTTP_401_UNAUTHORIZED)
    return None


def sede_de(valor):
    return por_id(Sede.objects.filter(activa=True), valor)


def unidad_de(producto):
    return producto.unidad_medida if producto.tipo_venta == 'fraccionado' else 'uds'


def datos_direccion(direccion):
    return {
        'id': str(direccion.id),
        'alias': direccion.alias,
        'direccion': direccion.direccion,
        'referencia': direccion.referencia,
        'es_principal': direccion.es_principal,
    }


def datos_carrito(cliente, sede):
    resumen = resumen_carrito(cliente, sede)
    config = configuracion()
    lineas = [
        {
            'producto_id': str(linea['producto'].id),
            'nombre': linea['producto'].nombre,
            'tipo_venta': linea['producto'].tipo_venta,
            'unidad': unidad_de(linea['producto']),
            'cantidad': numero(linea['cantidad']),
            'precio': dinero(linea['precio']),
            'subtotal': dinero(linea['subtotal']),
            'problema': linea['problema'],
        }
        for linea in resumen['lineas']
    ]
    return {
        'sede': {'id': str(sede.id), 'nombre': sede.nombre},
        'tasa': datos_tasa(sede),
        'lineas': lineas,
        'subtotal': dinero(resumen['subtotal']),
        'puede_pedir': bool(lineas) and not any(linea['problema'] for linea in lineas),
        'entrega': {'delivery_activo': config.delivery_activo, 'costo_delivery': dinero(config.costo_delivery)},
        'metodos': [
            {
                'id': metodo,
                'nombre': MetodoPago(metodo).label,
                'datos': datos,
                'moneda': MONEDA_METODO.get(metodo),
                'al_retirar': metodo == MetodoPago.EFECTIVO,
            }
            for metodo, datos in metodos_disponibles(config)
        ],
        'direcciones': [datos_direccion(d) for d in cliente.direcciones.all()],
    }


@vista_tienda(['GET', 'POST'])
def carrito(request):
    """GET ?sede= : el carrito con precios y disponibilidad de esa sede.
    POST {producto, cantidad, sede}: lo agrega (o suma si ya estaba)."""
    denegado = exigir_cliente(request)
    if denegado:
        return denegado
    datos = request.query_params if request.method == 'GET' else request.data
    sede = sede_de(datos.get('sede'))
    if sede is None:
        return error('Elige una sede.')
    if request.method == 'POST':
        producto = por_id(Producto.objects.filter(activo=True), request.data.get('producto'))
        if producto is None:
            return error('Ese producto no existe.')
        try:
            poner_en_carrito(request.cliente, producto, request.data.get('cantidad'))
        except ValidationError as exc:
            return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    return Response(datos_carrito(request.cliente, sede))


@vista_tienda(['PUT', 'DELETE'])
def linea_carrito(request, producto):
    """PUT {cantidad, sede}: cambia la cantidad. DELETE ?sede=: la quita."""
    denegado = exigir_cliente(request)
    if denegado:
        return denegado
    sede = sede_de(request.data.get('sede') if request.method == 'PUT' else request.query_params.get('sede'))
    if sede is None:
        return error('Elige una sede.')
    item = Producto.objects.filter(pk=producto).first()
    if item is None:
        return error('Ese producto no existe.', status.HTTP_404_NOT_FOUND)
    if request.method == 'DELETE':
        quitar_de_carrito(request.cliente, item)
    else:
        try:
            poner_en_carrito(request.cliente, item, request.data.get('cantidad'), sumar=False)
        except ValidationError as exc:
            return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    return Response(datos_carrito(request.cliente, sede))


@vista_tienda(['POST'])
def direcciones(request):
    """Guarda una dirección nueva del cliente y devuelve todas."""
    denegado = exigir_cliente(request)
    if denegado:
        return denegado
    texto = ' '.join((request.data.get('direccion') or '').split())
    if not texto:
        return Response(
            {'detalle': 'Revisa los campos marcados.', 'campos': {'direccion': 'Escribe la dirección.'}},
            status=status.HTTP_400_BAD_REQUEST,
        )
    cliente = request.cliente
    principal = bool(request.data.get('es_principal')) or not cliente.direcciones.exists()
    if principal:
        cliente.direcciones.update(es_principal=False)
    nueva = DireccionCliente.objects.create(
        cliente=cliente,
        alias=(request.data.get('alias') or '').strip()[:40] or None,
        direccion=texto,
        referencia=(request.data.get('referencia') or '').strip()[:200] or None,
        es_principal=principal,
    )
    return Response(
        {'id': str(nueva.id), 'direcciones': [datos_direccion(d) for d in cliente.direcciones.all()]},
        status=status.HTTP_201_CREATED,
    )


def estado_para_cliente(venta):
    """Cómo ve el cliente el estado de su pedido."""
    retiro = venta.tipo_entrega == Venta.TipoEntrega.RETIRO_TIENDA
    textos = {
        Venta.Estado.PENDIENTE: 'Pagas al retirar' if venta.pagar_al_retirar else 'Pago por verificar',
        Venta.Estado.APROBADO: 'Pedido confirmado',
        Venta.Estado.EN_EMPAQUE: 'Preparando tu pedido',
        Venta.Estado.LISTO_DESPACHO: 'Listo para retirar' if retiro else 'Listo para enviar',
        Venta.Estado.EN_CAMINO: 'En camino',
        Venta.Estado.ENTREGADO: 'Retirado' if retiro else 'Entregado',
        Venta.Estado.COMPLETADA: 'Retirado' if retiro else 'Entregado',
        Venta.Estado.CANCELADA: 'Cancelado',
    }
    return textos[venta.estado]


def datos_pedido(venta, con_detalle=False):
    datos = {
        'id': str(venta.id),
        'numero': venta.numero,
        'fecha': venta.fecha,
        'sede': venta.sede.nombre,
        'estado': venta.estado,
        'estado_texto': estado_para_cliente(venta),
        'tipo_entrega': venta.tipo_entrega,
        'subtotal': dinero(venta.subtotal),
        'costo_envio': dinero(venta.costo_envio),
        'total': dinero(venta.total),
        'items': venta.detalles.count(),
    }
    if con_detalle:
        pago = venta.pagos.filter(tipo='cobro').first()
        datos.update(
            {
                'direccion': datos_direccion(venta.direccion_entrega) if venta.direccion_entrega else None,
                'observaciones': venta.observaciones,
                'motivo_cancelacion': venta.motivo_cancelacion,
                'pagar_al_retirar': venta.pagar_al_retirar,
                'lineas': [
                    {
                        'nombre': d.producto.nombre,
                        'cantidad': numero(d.cantidad),
                        'unidad': unidad_de(d.producto),
                        'precio': dinero(d.precio_unitario),
                        'subtotal': dinero(d.subtotal),
                    }
                    for d in venta.detalles.select_related('producto')
                ],
                'pago': {
                    'metodo': pago.get_metodo_pago_display(),
                    'moneda': pago.moneda,
                    'monto': dinero(pago.monto),
                    'referencia': pago.referencia,
                    'validado': pago.validado,
                    'tiene_comprobante': bool(pago.comprobante_url),
                }
                if pago
                else None,
            }
        )
    return datos


@vista_tienda(['GET', 'POST'])
def pedidos(request):
    """GET: los pedidos del cliente. POST (multipart): convierte el carrito
    en un pedido, con la captura del comprobante en `comprobante`."""
    denegado = exigir_cliente(request)
    if denegado:
        return denegado
    if request.method == 'GET':
        lista = Venta.objects.filter(cliente=request.cliente, canal=Venta.Canal.ECOMMERCE).select_related('sede')
        return Response({'pedidos': [datos_pedido(v) for v in lista.order_by('-fecha')[:50]]})

    sede = sede_de(request.data.get('sede'))
    if sede is None:
        return error('Elige una sede.')
    try:
        ruta = None
        if request.FILES.get('comprobante') and request.data.get('metodo_pago') in MONEDA_METODO:
            ruta = guardar_comprobante(request.tienda.id, request.FILES['comprobante'])
        venta = crear_pedido(cliente=request.cliente, sede=sede, datos=request.data, comprobante=ruta)
    except ValidationError as exc:
        return Response(errores_de(exc), status=status.HTTP_400_BAD_REQUEST)
    return Response(datos_pedido(venta, con_detalle=True), status=status.HTTP_201_CREATED)


def pedido_del_cliente(request, pk):
    return (
        Venta.objects.filter(pk=pk, cliente=request.cliente, canal=Venta.Canal.ECOMMERCE)
        .select_related('sede', 'direccion_entrega')
        .first()
    )


@vista_tienda(['GET'])
def pedido(request, pk):
    denegado = exigir_cliente(request)
    if denegado:
        return denegado
    venta = pedido_del_cliente(request, pk)
    if venta is None:
        return error('Ese pedido no existe.', status.HTTP_404_NOT_FOUND)
    return Response(datos_pedido(venta, con_detalle=True))


@vista_tienda(['GET'])
def comprobante(request, pk):
    """La captura que subió el cliente (solo él la ve aquí)."""
    denegado = exigir_cliente(request)
    if denegado:
        return denegado
    venta = pedido_del_cliente(request, pk)
    pago = venta.pagos.filter(tipo='cobro').first() if venta else None
    archivo = abrir_comprobante(pago.comprobante_url if pago else None)
    if archivo is None:
        return error('Ese pedido no tiene comprobante.', status.HTTP_404_NOT_FOUND)
    return FileResponse(open(archivo[0], 'rb'), content_type=archivo[1])
