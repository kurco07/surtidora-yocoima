"""API para el frontend (Next.js). Primera versión, centrada en el POS.

Todas las rutas pasan por el mismo login de sesión y el mismo aislamiento
por empresa (TenantMiddleware + RLS) que el resto del sistema."""

import uuid
from decimal import Decimal, InvalidOperation

from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import ValidationError
from django.db.models import Q, Sum
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from caja.models import Caja, TasaCambio, TurnoCaja
from caja.servicios import abrir_turno
from catalogo.models import PrecioProducto, Producto, TipoCliente
from clientes.models import Cliente
from inventario.models import Lote
from tenants.contexto import usar_tenant
from tenants.models import ConfiguracionTienda, PersonalizacionMarca
from usuarios.models import ROLES_PANEL, ROLES_POS, Rol
from ventas.models import Venta
from ventas.pedidos import cobrar_al_retirar, entregar_en_tienda
from ventas.servicios import registrar_venta_mostrador


def dinero(valor):
    return None if valor is None else str(Decimal(valor).quantize(Decimal('0.01')))


def numero(valor):
    """Decimal sin ceros de sobra y sin notación científica: 10.000 -> '10'
    (str(Decimal('10.000').normalize()) daría '1E+1')."""
    return format(Decimal(valor).normalize(), 'f')


def error(mensaje, codigo=status.HTTP_400_BAD_REQUEST):
    return Response({'detalle': mensaje}, status=codigo)


def mensaje_de(exc):
    return ' '.join(exc.messages) if hasattr(exc, 'messages') else str(exc)


def puede_atender_pedidos(usuario):
    """Según el rol y la configuración de su empresa (ver ConfiguracionTienda)."""
    if usuario.es_plataforma or not usuario.rol:
        return False
    configuracion = ConfiguracionTienda.objects.filter(tenant_id=usuario.tenant_id).first() or ConfiguracionTienda()
    return configuracion.atiende_pedidos(usuario.rol.nombre)


def datos_usuario(usuario):
    marca = PersonalizacionMarca.objects.filter(tenant_id=usuario.tenant_id).first()
    return {
        'id': str(usuario.id),
        'nombre': usuario.nombre,
        'email': usuario.email,
        'rol': usuario.rol.nombre if usuario.rol else None,
        'empresa': usuario.tenant.nombre if usuario.tenant else None,
        'nombre_mostrado': marca.nombre_mostrado if marca else None,
        'es_plataforma': usuario.es_plataforma,
        'puede_usar_pos': bool(usuario.rol) and usuario.rol.nombre in ROLES_POS,
        'puede_usar_panel': bool(usuario.rol) and usuario.rol.nombre in ROLES_PANEL,
        'puede_editar_catalogo': bool(usuario.rol) and usuario.rol.nombre == Rol.ADMINISTRADOR,
        'puede_gestionar_personal': bool(usuario.rol) and usuario.rol.nombre == Rol.ADMINISTRADOR,
        'puede_gestionar_pedidos': puede_atender_pedidos(usuario),
    }


# --- Sesión -------------------------------------------------------------


@api_view(['GET'])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def csrf(request):
    """Deja la cookie CSRF que el frontend debe reenviar en cada POST."""
    return Response({'ok': True})


@api_view(['POST'])
@permission_classes([AllowAny])
def entrar(request):
    # DRF solo verifica CSRF a usuarios ya autenticados; el login también
    # debe exigirlo (evita que otro sitio te inicie sesión en una cuenta ajena).
    SessionAuthentication().enforce_csrf(request)
    email = (request.data.get('email') or '').strip().lower()
    clave = request.data.get('clave') or ''
    usuario = authenticate(request, username=email, password=clave)
    if usuario is None:
        return error('Email o contraseña incorrectos.', status.HTTP_401_UNAUTHORIZED)
    login(request, usuario)
    # Esta petición empezó sin sesión (anónima): se activa su empresa para
    # poder leer sus datos en la respuesta.
    with usar_tenant(usuario.tenant_id, plataforma=usuario.es_plataforma):
        return Response(datos_usuario(usuario))


@api_view(['POST'])
def salir(request):
    logout(request)
    return Response({'ok': True})


@api_view(['GET'])
def yo(request):
    return Response(datos_usuario(request.user))


# --- POS ----------------------------------------------------------------


def exigir_pos(usuario):
    if usuario.es_plataforma:
        return error('La cuenta de plataforma no opera cajas.', status.HTTP_403_FORBIDDEN)
    if not usuario.rol or usuario.rol.nombre not in ROLES_POS:
        return error('Tu rol no tiene acceso al punto de venta.', status.HTTP_403_FORBIDDEN)
    return None


def datos_tasa(sede):
    tasa = TasaCambio.vigente(sede)
    if tasa is None:
        return None
    return {'tasa': numero(tasa.tasa), 'fuente': tasa.fuente, 'desde': tasa.vigente_desde}


def turno_de(usuario):
    return (
        TurnoCaja.objects.select_related('caja__sede')
        .filter(usuario=usuario, estado=TurnoCaja.Estado.ABIERTO)
        .first()
    )


@api_view(['GET'])
def pos_estado(request):
    denegado = exigir_pos(request.user)
    if denegado:
        return denegado
    return Response(estado_pos(request.user))


def estado_pos(usuario):
    """Qué necesita el POS al abrir: el turno abierto del cajero (si hay) o
    las cajas de sus sedes para abrir uno."""
    turno = turno_de(usuario)
    sedes = []
    for sede in usuario.sedes_permitidas().filter(activa=True):
        cajas = []
        for caja in Caja.objects.filter(sede=sede, activa=True):
            abierto = caja.turno_abierto()
            cajas.append(
                {'id': str(caja.id), 'nombre': caja.nombre, 'ocupada_por': abierto.usuario.nombre if abierto else None}
            )
        sedes.append({'id': str(sede.id), 'nombre': sede.nombre, 'cajas': cajas, 'tasa': datos_tasa(sede)})
    return {
        'usuario': datos_usuario(usuario),
        'turno': None
        if turno is None
        else {
            'id': str(turno.id),
            'caja': turno.caja.nombre,
            'sede': {'id': str(turno.caja.sede.id), 'nombre': turno.caja.sede.nombre},
            'apertura': turno.fecha_apertura,
            'tasa': datos_tasa(turno.caja.sede),
        },
        'sedes': sedes,
    }


@api_view(['POST'])
def pos_abrir_turno(request):
    denegado = exigir_pos(request.user)
    if denegado:
        return denegado
    caja = Caja.objects.select_related('sede').filter(pk=request.data.get('caja')).first()
    if caja is None or caja.sede not in request.user.sedes_permitidas():
        return error('Esa caja no existe o no es de tus sedes.')
    try:
        fondos = {
            moneda: Decimal(str(request.data.get(campo) or 0))
            for moneda, campo in [('USD', 'fondo_usd'), ('VES', 'fondo_ves')]
        }
        abrir_turno(caja, request.user, fondos={m: f for m, f in fondos.items() if f > 0})
    except (ValidationError, InvalidOperation) as exc:
        return error(mensaje_de(exc) if isinstance(exc, ValidationError) else 'Monto de fondo inválido.')
    return Response(estado_pos(request.user), status=status.HTTP_201_CREATED)


def precios_vigentes(productos, sede, tasa):
    """{(producto_id, tipo_cliente_id): precio en USD}: el propio de la sede
    si existe; si no, el general. En una sola consulta."""
    elegidos = {}
    consulta = (
        PrecioProducto.objects.filter(producto__in=productos, vigente_desde__lte=timezone.now())
        .filter(Q(sede=sede) | Q(sede__isnull=True))
        .order_by('vigente_desde')
    )
    for precio in consulta:
        clave = (precio.producto_id, precio.tipo_cliente_id)
        actual = elegidos.get(clave)
        # El de la sede gana al general; entre iguales, el más reciente.
        if actual is None or precio.sede_id is not None or actual.sede_id is None:
            elegidos[clave] = precio
    resultado = {}
    for clave, precio in elegidos.items():
        if precio.moneda == 'USD':
            resultado[clave] = precio.precio
        elif tasa:
            resultado[clave] = (precio.precio / tasa.tasa).quantize(Decimal('0.01'))
    return resultado


@api_view(['GET'])
def pos_catalogo(request):
    """Productos disponibles en la sede del turno, con precios Detal y
    Mayorista vigentes y stock. Las presentaciones van dentro de su producto
    base (botón 'Elegir presentación')."""
    denegado = exigir_pos(request.user)
    if denegado:
        return denegado
    turno = turno_de(request.user)
    if turno is None:
        return error('Abre un turno de caja primero.', status.HTTP_409_CONFLICT)
    return Response(catalogo_de_sede(turno.caja.sede))


def catalogo_de_sede(sede):
    """Productos disponibles en la sede, con precios Detal y Mayorista
    vigentes y stock. Las presentaciones van dentro de su producto base.
    Lo usan el POS y la tienda online."""
    tasa = TasaCambio.vigente(sede)
    productos = list(
        Producto.objects.disponibles_en(sede).select_related('categoria__categoria_padre', 'marca')
    )
    detal = TipoCliente.objects.get(nombre=TipoCliente.DETAL)
    mayor = TipoCliente.objects.get(nombre=TipoCliente.MAYORISTA)
    precios = precios_vigentes(productos, sede, tasa)
    stock = dict(
        Lote.objects.filter(sede=sede, producto__in=productos)
        .values_list('producto')
        .annotate(total=Sum('cantidad_actual'))
    )

    def principal(categoria):
        return categoria.categoria_padre or categoria

    def datos(producto):
        return {
            'id': str(producto.id),
            'nombre': producto.nombre,
            'categoria_id': str(principal(producto.categoria).id),
            'subcategoria': producto.categoria.nombre,
            'marca': producto.marca.nombre if producto.marca else None,
            'tipo_venta': producto.tipo_venta,
            'unidad': producto.unidad_medida,
            'contenido': f'{producto.contenido_neto.normalize():f} {producto.unidad_contenido}'
            if producto.contenido_neto
            else None,
            'precio_detal': dinero(precios.get((producto.id, detal.id))),
            'precio_mayorista': dinero(precios.get((producto.id, mayor.id))),
            'stock': numero(stock.get(producto.id) or 0),
            'presentaciones': [],
        }

    por_id = {p.id: datos(p) for p in productos}
    tarjetas = []
    for producto in productos:
        item = por_id[producto.id]
        if producto.producto_base_id in por_id:
            por_id[producto.producto_base_id]['presentaciones'].append(item)
        else:
            tarjetas.append(item)

    categorias = {}
    for producto in productos:
        cat = principal(producto.categoria)
        categorias[cat.id] = {'id': str(cat.id), 'nombre': cat.nombre}
    return {
        'sede': {'id': str(sede.id), 'nombre': sede.nombre},
        'tasa': datos_tasa(sede),
        'categorias': sorted(categorias.values(), key=lambda c: c['nombre']),
        'productos': tarjetas,
    }



@api_view(['GET'])
def pos_clientes(request):
    denegado = exigir_pos(request.user)
    if denegado:
        return denegado
    texto = (request.query_params.get('q') or '').strip()
    clientes = Cliente.objects.filter(activo=True).select_related('tipo_cliente')
    if texto:
        clientes = clientes.filter(
            Q(nombre__icontains=texto) | Q(documento__icontains=texto) | Q(telefono__icontains=texto)
        )
    return Response(
        [
            {
                'id': str(c.id),
                'nombre': c.nombre,
                'documento': c.documento,
                'telefono': c.telefono,
                'tipo': c.tipo_cliente.nombre,
            }
            for c in clientes[:20]
        ]
    )


def leer_pagos(datos):
    """Los pagos que manda el cobro del POS. Lanza KeyError/ValueError/
    InvalidOperation si vienen incompletos (quien llama responde 400)."""
    return [
        {
            'tipo': pago.get('tipo', 'cobro'),
            'metodo_pago': pago['metodo_pago'],
            'moneda': pago['moneda'],
            'monto': Decimal(str(pago['monto'])),
            'referencia': pago.get('referencia') or None,
        }
        for pago in datos.get('pagos') or []
    ]


@api_view(['POST'])
def pos_registrar_venta(request):
    denegado = exigir_pos(request.user)
    if denegado:
        return denegado
    turno = turno_de(request.user)
    if turno is None:
        return error('No tienes un turno de caja abierto.', status.HTTP_409_CONFLICT)
    datos = request.data
    try:
        cliente = None
        if datos.get('cliente'):
            cliente = Cliente.objects.filter(pk=datos['cliente']).first()
            if cliente is None:
                return error('El cliente no existe.')
        pedidas = datos.get('lineas') or []
        productos = Producto.objects.in_bulk([linea['producto'] for linea in pedidas])
        lineas = []
        for linea in pedidas:
            producto = productos.get(uuid.UUID(str(linea['producto'])))
            if producto is None:
                return error('Uno de los productos no existe.')
            lineas.append((producto, Decimal(str(linea['cantidad']))))
        pagos = leer_pagos(datos)
        venta = registrar_venta_mostrador(
            turno=turno,
            usuario=request.user,
            lineas=lineas,
            pagos=pagos,
            cliente=cliente,
            observaciones=datos.get('observaciones') or None,
        )
    except ValidationError as exc:
        return error(mensaje_de(exc))
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return error('Datos de la venta incompletos o inválidos.')
    return Response(
        {
            'id': str(venta.id),
            'numero': venta.numero,
            'sede': venta.sede.nombre,
            'total': dinero(venta.total),
            'pagado': dinero(venta.total_pagado()),
            'tipo_cliente': venta.tipo_cliente.nombre,
            'cliente': venta.cliente.nombre if venta.cliente else None,
            'vueltos': [
                {'metodo_pago': p.get_metodo_pago_display(), 'moneda': p.moneda, 'monto': dinero(p.monto)}
                for p in venta.pagos.filter(tipo='vuelto')
            ],
        },
        status=status.HTTP_201_CREATED,
    )


# --- Pedidos online que se pagan al retirar (cobro en caja) ------------------


@api_view(['GET'])
def pos_pedidos_retiro(request):
    """Pedidos online con retiro en la sede del turno: los que se cobran al
    retirar y los ya pagados en línea (solo se entregan). Solo los listos se
    pueden cobrar o entregar; los demás se muestran "en preparación"."""
    denegado = exigir_pos(request.user)
    if denegado:
        return denegado
    turno = turno_de(request.user)
    if turno is None:
        return error('Abre un turno de caja primero.', status.HTTP_409_CONFLICT)
    pedidos = (
        Venta.objects.filter(
            sede=turno.caja.sede,
            canal=Venta.Canal.ECOMMERCE,
            tipo_entrega=Venta.TipoEntrega.RETIRO_TIENDA,
            estado__in=[Venta.Estado.APROBADO, Venta.Estado.EN_EMPAQUE, Venta.Estado.LISTO_DESPACHO],
        )
        .select_related('cliente', 'tipo_cliente')
        .order_by('fecha')
    )
    return Response(
        {
            'pedidos': [
                {
                    'id': str(v.id),
                    'numero': v.numero,
                    'cliente': v.cliente.nombre,
                    'telefono': v.cliente.telefono,
                    'tipo_cliente': v.tipo_cliente.nombre,
                    'total': dinero(v.total),
                    # Ya pagado en línea: no se cobra, solo se entrega.
                    'pagado': not v.pagar_al_retirar,
                    'listo': v.estado == Venta.Estado.LISTO_DESPACHO,
                    'estado': v.get_estado_display(),
                    'fecha': v.fecha,
                    'lineas': [
                        {
                            'nombre': d.producto.nombre,
                            'cantidad': numero(d.cantidad),
                            'subtotal': dinero(d.subtotal),
                        }
                        for d in v.detalles.select_related('producto')
                    ],
                }
                for v in pedidos
            ]
        }
    )


@api_view(['POST'])
def pos_cobrar_pedido(request, pk):
    denegado = exigir_pos(request.user)
    if denegado:
        return denegado
    turno = turno_de(request.user)
    if turno is None:
        return error('No tienes un turno de caja abierto.', status.HTTP_409_CONFLICT)
    venta = Venta.objects.filter(pk=pk, sede=turno.caja.sede).first()
    if venta is None:
        return error('Ese pedido no existe en esta sede.', status.HTTP_404_NOT_FOUND)
    try:
        venta = cobrar_al_retirar(venta, turno, request.user, leer_pagos(request.data))
    except ValidationError as exc:
        return error(mensaje_de(exc))
    except (KeyError, TypeError, ValueError, InvalidOperation):
        return error('Datos del pago incompletos o inválidos.')
    return Response(
        {
            'id': str(venta.id),
            'numero': venta.numero,
            'total': dinero(venta.total),
            'pagado': dinero(venta.total_pagado()),
            'cliente': venta.cliente.nombre,
            'vueltos': [
                {'metodo_pago': p.get_metodo_pago_display(), 'moneda': p.moneda, 'monto': dinero(p.monto)}
                for p in venta.pagos.filter(tipo='vuelto')
            ],
        }
    )


@api_view(['POST'])
def pos_entregar_pedido(request, pk):
    """El cliente retira un pedido que ya pagó en línea: solo se entrega."""
    denegado = exigir_pos(request.user)
    if denegado:
        return denegado
    turno = turno_de(request.user)
    if turno is None:
        return error('No tienes un turno de caja abierto.', status.HTTP_409_CONFLICT)
    venta = Venta.objects.filter(pk=pk, sede=turno.caja.sede).select_related('cliente').first()
    if venta is None:
        return error('Ese pedido no existe en esta sede.', status.HTTP_404_NOT_FOUND)
    try:
        venta = entregar_en_tienda(venta, request.user, turno.caja.sede)
    except ValidationError as exc:
        return error(mensaje_de(exc))
    return Response({'id': str(venta.id), 'numero': venta.numero, 'cliente': venta.cliente.nombre})
