"""Datos de ejemplo para probar la plataforma (catálogo, precios, inventario,
proveedores y personal) en una sede. Basado en la lista de precios real de
Surtidora Yocoima."""

import secrets
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from catalogo.models import (
    CategoriaProducto,
    Marca,
    PrecioProducto,
    Producto,
    ProductoSede,
    TipoCliente,
)
from inventario.models import Lote, MovimientoInventario
from proveedores.models import Proveedor
from tenants.contexto import usar_tenant
from tenants.models import PersonalizacionMarca, Sede, Suscripcion, Tenant
from usuarios.models import Rol, Usuario, UsuarioSede

D = Decimal

CATEGORIAS = {
    'Materias primas': ['Harinas y almidones', 'Azúcares', 'Frutos secos y semillas', 'Leudantes y aditivos'],
    'Chocolatería': ['Cacao', 'Coberturas'],
    'Decoración': ['Esencias', 'Grageas y sprinkles', 'Brillos y glaseados'],
    'Empaques': ['Cajas para tortas', 'Bases y discos', 'Capacillos', 'Capuchos para panettone'],
    'Utensilios y fiesta': [],
}

MARCAS = ['Nevazúcar', 'El Negrito', 'Mauripan', 'Angel', 'Wepa', 'Kem', 'Bravo Crem', 'STM', 'Party Time']

PROVEEDORES = [
    ('Distribuidora La Repostera C.A.', 'J-40123456-7', '0241-8234567', 'ventas@larepostera.test'),
    ('Chocolates y Coberturas del Centro', 'J-31987654-2', '0243-2456789', 'pedidos@choco-centro.test'),
    ('Empaques Andinos C.A.', 'J-50246813-9', '0276-3421098', 'contacto@empaquesandinos.test'),
]

# Productos a granel (se venden fraccionados). Precio al mayor por kg o litro;
# las presentaciones son bolsitas/envases armados que se venden al detal.
# (nombre, subcategoría, marca, unidad, precio mayor, stock mínimo, proveedor,
#  presentaciones [(contenido, precio detal)], cantidad del lote, días para vencer)
GRANEL = [
    ('Afrecho', 'Harinas y almidones', None, 'kg', '3.00', 5, 0, [(500, '1.75'), (250, '0.90')], 25, 120),
    ('Maicena', 'Harinas y almidones', None, 'kg', '2.72', 10, 0, [(1000, '4.40'), (500, '2.20')], 50, 300),
    ('Avena en hojuelas', 'Harinas y almidones', None, 'kg', '4.10', 5, 0, [(500, '2.05'), (250, '1.03')], 20, 180),
    ('Azúcar pulverizada', 'Azúcares', 'Nevazúcar', 'kg', '6.00', 10, 0, [(500, '3.00'), (250, '1.50')], 30, 365),
    ('Ajonjolí blanco', 'Frutos secos y semillas', None, 'kg', '20.00', 2, 0, [(90, '1.90')], 5, 200),
    ('Almendra fileteada', 'Frutos secos y semillas', None, 'kg', '30.00', 2, 0, [(100, '4.00'), (50, '2.00')], 5, 150),
    ('Nueces', 'Frutos secos y semillas', None, 'kg', '40.00', 1, 0, [(100, '2.40')], 3, 20),
    ('Bicarbonato', 'Leudantes y aditivos', None, 'kg', '25.00', 1, 0, [(50, '1.40')], 2, 400),
    ('Benzoato', 'Leudantes y aditivos', None, 'kg', '16.00', 1, 0, [(500, '8.00'), (250, '4.00'), (100, '1.60')], 5, 500),
    ('Goma guar', 'Leudantes y aditivos', None, 'kg', '20.00', 1, 0, [(100, '2.00')], 2, 360),
    ('Cacao en polvo', 'Cacao', None, 'kg', '27.00', 3, 1, [(100, '1.20'), (50, '0.60')], 10, 25),
    ('Gotas de cobertura de chocolate con leche', 'Coberturas', 'STM', 'kg', '20.00', 3, 1, [], 10, 240),
    ('Canela en polvo', 'Esencias', None, 'kg', '37.00', 1, 0, [(20, '1.00')], 2, 300),
    ('Esencia de almendra', 'Esencias', None, 'l', '12.00', 1, 0, [(60, '1.00')], 4, 400),
    ('Carnaval de colores', 'Grageas y sprinkles', None, 'kg', '8.00', 2, 0, [(50, '0.55')], 5, 365),
    ('Brillo gel neutro', 'Brillos y glaseados', 'Kem', 'kg', '12.00', 5, 0, [(200, '2.00')], 10, 90),
]

# Productos por unidad. (nombre, subcategoría, marca, precio mayor, contenido
# (cantidad, unidad) o None, stock mínimo, proveedor, cantidad del lote, días para vencer)
POR_UNIDAD = [
    ('Caja para tortas blanca 35x35x10', 'Cajas para tortas', None, '1.60', None, 20, 2, 100, None),
    ('Caja para tortas blanca 40x40x10', 'Cajas para tortas', None, '1.90', None, 20, 2, 80, None),
    ('Base rectangular brazo gitano dorada 15x40', 'Bases y discos', None, '1.50', None, 10, 2, 40, None),
    ('Disco dorado 14" 35 cm', 'Bases y discos', 'Wepa', '1.50', None, 10, 2, 50, None),
    ('Capuchos para panettone 1 kg', 'Capuchos para panettone', None, '1.10', None, 50, 2, 200, None),
    ('Capuchos para panettone 1/2 kg', 'Capuchos para panettone', None, '0.80', None, 50, 2, 200, None),
    ('Capuchos para panettone 100 g', 'Capuchos para panettone', None, '0.30', None, 50, 2, 300, None),
    ('Levadura instantánea dorada', 'Leudantes y aditivos', 'Mauripan', '7.00', (500, 'g'), 5, 0, 24, 45),
    ('Levadura instantánea', 'Leudantes y aditivos', 'Angel', '7.00', (500, 'g'), 5, 0, 24, 60),
    ('Vainilla 300 ml', 'Esencias', 'El Negrito', '4.00', (300, 'ml'), 6, 0, 36, 540),
    ('Vainilla 150 ml', 'Esencias', 'El Negrito', '2.00', (150, 'ml'), 6, 0, 48, 540),
    ('Crema chantilly 200 ml', 'Coberturas', 'Bravo Crem', '2.50', (200, 'ml'), 6, 1, 24, 30),
    ('Mariposas decorativas grandes (paquete)', 'Utensilios y fiesta', 'Party Time', '1.90', (10, 'unidad'), 5, 2, 20, None),
    ('Mini juego de aperitivo (tenedores y platicos)', 'Utensilios y fiesta', None, '8.00', None, 3, 2, 10, None),
]

# Capacillos: se compran por millar y se venden al detal en paquetes de 25.
CAPACILLOS = [
    ('Capacillos blancos N° 10', '11.00', '0.60'),
    ('Capacillos blancos N° 8', '10.00', '0.50'),
    ('Capacillos blancos N° 6', '9.00', '0.40'),
]

# (nombre, email, rol, sedes ('todas' o lista), acceso al panel, grupo, teléfono)
PERSONAL = [
    ('Carmen Rodríguez', 'dueno', Rol.ADMINISTRADOR, 'todas', True, None, '0414-5551001'),
    ('Roberto Salas', 'gerente.norte', Rol.GERENTE, ['norte'], True, None, '0414-5551007'),
    ('Luis Pérez', 'cajero.norte', Rol.CAJERO, ['norte'], True, 'Caja', '0414-5551002'),
    ('María González', 'almacen.norte', Rol.ALMACENISTA, ['norte'], True, 'Almacén', '0424-5551003'),
    ('José Martínez', 'repartidor.norte', Rol.REPARTIDOR, ['norte'], False, None, '0412-5551004'),
    ('Ana Torres', 'despacho', Rol.ENCARGADO_DESPACHO, ['norte', 'sur'], False, None, '0416-5551005'),
    ('Pedro Ramírez', 'cajero.sur', Rol.CAJERO, ['sur'], True, 'Caja', '0414-5551006'),
]

# Cliente de la tienda online (tabla Cliente, no Usuario) para el botón del login.
CLIENTE_DEMO = {
    'nombre': 'Valentina Rojas',
    'email': 'cliente@surtidora-yocoima.test',
    'documento': 'V-25123456',
    'telefono': '0414-5552001',
}

PERMISOS_GRUPO = {
    'Caja': [
        ('catalogo', 'view_producto'),
        ('catalogo', 'view_precioproducto'),
        ('catalogo', 'view_productosede'),
        ('catalogo', 'view_categoriaproducto'),
        ('catalogo', 'view_marca'),
        ('inventario', 'view_lote'),
    ],
    'Almacén': [
        ('catalogo', 'view_producto'),
        ('catalogo', 'view_categoriaproducto'),
        ('catalogo', 'view_marca'),
        ('catalogo', 'view_productosede'),
        ('catalogo', 'change_productosede'),
        ('proveedores', 'view_proveedor'),
        ('proveedores', 'add_proveedor'),
        ('proveedores', 'change_proveedor'),
        ('inventario', 'view_lote'),
        ('inventario', 'add_lote'),
        ('inventario', 'change_lote'),
        ('inventario', 'view_movimientoinventario'),
        ('inventario', 'add_movimientoinventario'),
    ],
}


def redondear(valor):
    return D(valor).quantize(D('0.01'), rounding=ROUND_HALF_UP)


class Command(BaseCommand):
    help = 'Carga datos de ejemplo en una empresa vacía (catálogo, precios, inventario y personal).'

    def add_arguments(self, parser):
        parser.add_argument('--empresa', default='surtidora-yocoima', help='Slug de la empresa.')
        parser.add_argument('--sede', default='norte', help='Sede que recibe el catálogo e inventario.')
        parser.add_argument('--clave', help='Contraseña para el personal (si no, se genera una).')

    def handle(self, *args, empresa, sede, clave=None, **options):
        tenant = Tenant.objects.filter(slug=empresa).first()
        if tenant is None:
            raise CommandError(f'No existe la empresa "{empresa}". Créala con crear_tenant.')
        clave = clave or secrets.token_urlsafe(9)

        with usar_tenant(tenant.id), transaction.atomic():
            if Producto.objects.exists():
                raise CommandError(
                    f'"{tenant}" ya tiene productos: este comando es solo para una empresa vacía.'
                )
            self.sedes = {s.nombre.lower().replace('sede ', ''): s for s in Sede.objects.all()}
            if sede not in self.sedes:
                raise CommandError(f'No hay una sede "{sede}". Sedes: {", ".join(self.sedes)}.')
            self.sede = self.sedes[sede]
            self.detal = TipoCliente.objects.get(nombre=TipoCliente.DETAL)
            self.mayor = TipoCliente.objects.get(nombre=TipoCliente.MAYORISTA)
            self.ahora = timezone.now()
            self.hoy = date.today()

            self.cargar_empresa(tenant)
            self.cargar_personal(tenant, clave)
            self.cargar_cliente_demo(clave)
            self.cargar_catalogo()
            self.cargar_granel()
            self.cargar_por_unidad()
            self.cargar_capacillos()
            self.ejemplos_de_precios()

        self.stdout.write(self.style.SUCCESS(f'Datos de ejemplo cargados en "{tenant}" ({self.sede}).'))
        self.stdout.write(f'Contraseña del personal y del cliente: {clave}')
        for nombre, usuario, *_ in PERSONAL:
            self.stdout.write(f'  {usuario}@surtidora-yocoima.test  ({nombre})')
        self.stdout.write(f"  {CLIENTE_DEMO['email']}  ({CLIENTE_DEMO['nombre']}, tienda)")

    # --- Empresa --------------------------------------------------------

    def cargar_empresa(self, tenant):
        marca = PersonalizacionMarca.objects.filter(tenant=tenant).first() or PersonalizacionMarca(
            tenant=tenant
        )
        marca.nombre_mostrado = tenant.nombre
        marca.color_primario = '#D35400'
        marca.color_secundario = '#4E342E'
        marca.full_clean()
        marca.save()
        Suscripcion.objects.create(
            plan='Pro',
            precio_acordado=D('30.00'),
            moneda='USD',
            proveedor_de_pago='Zelle',
            referencia_externa='DEMO-0001',
            proximo_cobro=self.hoy + timedelta(days=30),
        )
        norte, sur = self.sedes.get('norte'), self.sedes.get('sur')
        if norte:
            norte.direccion = norte.direccion or 'Av. Bolívar Norte, C.C. Las Acacias, local 12'
            norte.telefono = norte.telefono or '0241-8250011'
            norte.save()
        if sur:
            sur.direccion = sur.direccion or 'Calle Páez con Av. Lara, local 3'
            sur.telefono = sur.telefono or '0241-8250022'
            sur.save()

    # --- Personal -------------------------------------------------------

    def cargar_personal(self, tenant, clave):
        grupos = {}
        for nombre_grupo, permisos in PERMISOS_GRUPO.items():
            grupo, _ = Group.objects.get_or_create(name=nombre_grupo)
            grupo.permissions.set(
                Permission.objects.get(content_type__app_label=app, codename=codigo)
                for app, codigo in permisos
            )
            grupos[nombre_grupo] = grupo

        self.personal = {}
        for nombre, usuario, rol, sedes, staff, grupo, telefono in PERSONAL:
            email = f'{usuario}@surtidora-yocoima.test'
            if Usuario._base_manager.filter(email=email).exists():
                raise CommandError(f'Ya existe un usuario {email}.')
            persona = Usuario.objects.create_user(
                email,
                nombre,
                clave,
                tenant=tenant,
                rol=Rol.objects.get(nombre=rol),
                telefono=telefono,
                is_staff=staff,
                # El dueño administra todo el panel de su empresa.
                is_superuser=rol == Rol.ADMINISTRADOR,
                acceso_todas_sedes=sedes == 'todas',
            )
            if sedes != 'todas':
                for clave_sede in sedes:
                    UsuarioSede.objects.create(usuario=persona, sede=self.sedes[clave_sede])
            if grupo:
                persona.groups.add(grupos[grupo])
            self.personal[usuario] = persona
            self.almacenista = self.personal['almacen.norte']
            self.cajero = self.personal['cajero.norte']

    def cargar_cliente_demo(self, clave):
        """Cliente con cuenta en la tienda online (botón del login del portafolio)."""
        from clientes.models import Cliente

        email = CLIENTE_DEMO['email']
        if Cliente.objects.filter(email__iexact=email).exists():
            return
        cliente = Cliente(
            tipo_cliente=self.detal,
            nombre=CLIENTE_DEMO['nombre'],
            email=email,
            documento=CLIENTE_DEMO['documento'],
            telefono=CLIENTE_DEMO['telefono'],
        )
        cliente.set_password(clave)
        cliente.save()

    # --- Catálogo -------------------------------------------------------

    def cargar_catalogo(self):
        self.categorias = {}
        for principal, subcategorias in CATEGORIAS.items():
            padre = CategoriaProducto.objects.create(nombre=principal)
            self.categorias[principal] = padre
            for nombre in subcategorias:
                self.categorias[nombre] = CategoriaProducto.objects.create(
                    nombre=nombre, categoria_padre=padre
                )
        self.marcas = {nombre: Marca.objects.create(nombre=nombre) for nombre in MARCAS}
        self.proveedores = [
            Proveedor.objects.create(
                nombre=nombre, rif=rif, telefono=telefono, email=email, direccion='Valencia, Carabobo'
            )
            for nombre, rif, telefono, email in PROVEEDORES
        ]
        self.numero_lote = 0

    def crear_producto(self, **campos):
        producto = Producto(**campos)
        producto.full_clean()
        producto.save()
        ProductoSede.objects.create(producto=producto, sede=self.sede)
        return producto

    def precio(self, producto, tipo, monto, sede=None, dias_atras=30):
        PrecioProducto.objects.create(
            producto=producto,
            tipo_cliente=tipo,
            sede=sede,
            precio=redondear(monto),
            moneda='USD',
            vigente_desde=self.ahora - timedelta(days=dias_atras),
        )

    def lote(self, producto, cantidad, costo, dias_vence, proveedor=None):
        self.numero_lote += 1
        return Lote(
            sede=self.sede,
            producto=producto,
            proveedor=proveedor,
            numero_lote=f'N-{self.hoy:%y%m}-{self.numero_lote:03d}',
            fecha_ingreso=self.hoy - timedelta(days=10),
            fecha_vencimiento=self.hoy + timedelta(days=dias_vence) if dias_vence else None,
            cantidad_inicial=D(cantidad),
            cantidad_actual=D(0),
            costo_unitario=D(costo).quantize(D('0.0001')),
        )

    def movimientos(self, lote, *pasos):
        """Guarda el lote y registra sus movimientos; la cantidad actual
        queda como la suma de todos ellos."""
        lote.cantidad_actual = sum((D(cantidad) for _, cantidad, _ in pasos), D(0))
        lote.save()
        for tipo, cantidad, usuario in pasos:
            MovimientoInventario.objects.create(
                lote=lote, usuario=usuario, tipo_movimiento=tipo, cantidad=D(cantidad)
            )

    def cargar_granel(self):
        for (nombre, sub, marca, unidad, mayor, minimo, proveedor, presentaciones,
             cantidad, dias_vence) in GRANEL:
            base = self.crear_producto(
                categoria=self.categorias[sub],
                marca=self.marcas.get(marca),
                nombre=nombre,
                tipo_venta='fraccionado',
                unidad_medida=unidad,
                stock_minimo=minimo,
            )
            self.precio(base, self.mayor, mayor)
            costo = D(mayor) * D('0.7')
            lote_base = self.lote(base, cantidad, costo, dias_vence, self.proveedores[proveedor])

            # Se fracciona 1 kg/l por cada presentación (HU10).
            fraccionado = D(0)
            lotes_presentacion = []
            unidad_contenido = 'g' if unidad == 'kg' else 'ml'
            for contenido, precio_detal in presentaciones:
                bolsa = self.crear_producto(
                    categoria=self.categorias[sub],
                    marca=self.marcas.get(marca),
                    nombre=f'{nombre} {contenido} {unidad_contenido}',
                    tipo_venta='unidad',
                    unidad_medida='unidad',
                    producto_base=base,
                    contenido_neto=contenido,
                    unidad_contenido=unidad_contenido,
                    stock_minimo=10,
                )
                self.precio(bolsa, self.detal, precio_detal)
                bolsas = int(1000 // contenido)
                fraccionado += D(bolsas * contenido) / 1000
                costo_bolsa = costo * D(contenido) / 1000 + D('0.05')
                lotes_presentacion.append((self.lote(bolsa, bolsas, costo_bolsa, dias_vence), bolsas))

            vendido = min(D(2), (D(cantidad) - fraccionado) / 2)
            self.movimientos(
                lote_base,
                ('entrada', cantidad, self.almacenista),
                *([('fraccionamiento_salida', -fraccionado, self.almacenista)] if fraccionado else []),
                *([('venta', -vendido, self.cajero)] if vendido > 0 else []),
            )
            for lote_bolsa, bolsas in lotes_presentacion:
                self.movimientos(
                    lote_bolsa,
                    ('fraccionamiento_entrada', bolsas, self.almacenista),
                    ('venta', -min(3, bolsas // 2), self.cajero),
                )

    def cargar_por_unidad(self):
        for (nombre, sub, marca, mayor, contenido, minimo, proveedor, cantidad,
             dias_vence) in POR_UNIDAD:
            producto = self.crear_producto(
                categoria=self.categorias[sub],
                marca=self.marcas.get(marca),
                nombre=nombre,
                tipo_venta='unidad',
                unidad_medida='unidad',
                contenido_neto=contenido[0] if contenido else None,
                unidad_contenido=contenido[1] if contenido else None,
                stock_minimo=minimo,
            )
            self.precio(producto, self.mayor, mayor)
            self.precio(producto, self.detal, D(mayor) * D('1.2'))
            lote = self.lote(producto, cantidad, D(mayor) * D('0.65'), dias_vence, self.proveedores[proveedor])
            self.movimientos(
                lote,
                ('entrada', cantidad, self.almacenista),
                ('venta', -(cantidad // 10), self.cajero),
            )

    def cargar_capacillos(self):
        for nombre, precio_millar, precio_25 in CAPACILLOS:
            millar = self.crear_producto(
                categoria=self.categorias['Capacillos'],
                nombre=f'{nombre} (millar)',
                tipo_venta='unidad',
                unidad_medida='unidad',
                contenido_neto=1000,
                unidad_contenido='unidad',
                stock_minimo=5,
            )
            self.precio(millar, self.mayor, precio_millar)
            paquete = self.crear_producto(
                categoria=self.categorias['Capacillos'],
                nombre=f'{nombre} (paquete de 25)',
                tipo_venta='unidad',
                unidad_medida='unidad',
                producto_base=millar,
                contenido_neto=25,
                unidad_contenido='unidad',
                stock_minimo=10,
            )
            self.precio(paquete, self.detal, precio_25)
            costo = D(precio_millar) * D('0.65')
            self.movimientos(
                self.lote(millar, 10, costo, None, self.proveedores[2]),
                ('entrada', 10, self.almacenista),
                ('fraccionamiento_salida', -1, self.almacenista),
                ('venta', -2, self.cajero),
            )
            self.movimientos(
                self.lote(paquete, 40, costo / 40, None),
                ('fraccionamiento_entrada', 40, self.almacenista),
                ('venta', -6, self.cajero),
            )

    def ejemplos_de_precios(self):
        """Casos para probar: historial de precios, precio propio de la sede,
        ajuste de inventario y un producto que la sede dejó de vender."""
        afrecho = Producto.objects.get(nombre='Afrecho')
        # Historial: antes costaba 2.80 al mayor; el vigente (3.00) es de hace 30 días.
        self.precio(afrecho, self.mayor, '2.80', dias_atras=90)
        # Precio propio de la sede: en esta sede el cacao de 100 g sale más caro.
        self.precio(Producto.objects.get(nombre='Cacao en polvo 100 g'), self.detal, '1.30', sede=self.sede, dias_atras=5)
        # Ajuste: se encontró una caja dañada en el conteo.
        lote = Lote.objects.get(producto__nombre='Caja para tortas blanca 35x35x10')
        MovimientoInventario.objects.create(
            lote=lote, usuario=self.almacenista, tipo_movimiento='ajuste', cantidad=-1
        )
        lote.cantidad_actual -= 1
        lote.save()
        # Stock mínimo propio de la sede para un producto que rota mucho aquí.
        ProductoSede.objects.filter(producto__nombre='Azúcar pulverizada', sede=self.sede).update(
            stock_minimo=20
        )
        # Producto que la sede dejó de vender (se conserva el historial).
        ProductoSede.objects.filter(
            producto__nombre='Mini juego de aperitivo (tenedores y platicos)', sede=self.sede
        ).update(disponible=False)
