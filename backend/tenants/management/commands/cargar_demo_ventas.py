"""Datos de ejemplo de la Fase 2 (clientes, cajas, tasas, turnos y ventas).
Requiere los datos de `cargar_demo`. Las ventas se registran con el mismo
servicio que usará el POS, así el stock, los movimientos y los pagos quedan
coherentes."""

from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from caja.models import Caja, TasaCambio
from caja.servicios import abrir_turno, cerrar_turno, montos_esperados
from catalogo.models import Producto, TipoCliente
from clientes.models import Cliente
from tenants.contexto import usar_tenant
from tenants.models import Sede, Tenant
from usuarios.models import Usuario
from ventas.models import Venta
from ventas.servicios import calcular_vuelto, cotizar, registrar_venta_mostrador

D = Decimal

# (nombre, tipo, documento, teléfono, email)
CLIENTES = [
    ('María Pérez', 'Detal', 'V-14567890', '0414-6001001', 'maria.perez@correo.test'),
    ('Carlos Mendoza', 'Detal', 'V-20111222', '0424-6001002', None),
    ('Luisa Fernández', 'Detal', None, '0412-6001003', None),
    ('Dulcería La Abuela', 'Mayorista', 'J-41234567-8', '0241-6001004', 'pedidos@laabuela.test'),
    ('Panadería El Trigal C.A.', 'Mayorista', 'J-30987654-1', '0241-6001005', 'compras@eltrigal.test'),
    ('Repostería Sweet Home', 'Mayorista', 'J-50123789-0', '0414-6001006', 'sweethome@correo.test'),
]


class Command(BaseCommand):
    help = 'Carga clientes, cajas, tasas, turnos y ventas de ejemplo (requiere cargar_demo).'

    def add_arguments(self, parser):
        parser.add_argument('--empresa', default='surtidora-yocoima')

    def handle(self, *args, empresa, **options):
        tenant = Tenant.objects.filter(slug=empresa).first()
        if tenant is None:
            raise CommandError(f'No existe la empresa "{empresa}".')
        with usar_tenant(tenant.id), transaction.atomic():
            if not Producto.objects.exists():
                raise CommandError('Primero carga el catálogo con: manage.py cargar_demo')
            if Cliente.objects.exists() or Venta.objects.exists():
                raise CommandError(f'"{tenant}" ya tiene clientes o ventas.')
            sedes = {s.nombre.lower().replace('sede ', ''): s for s in Sede.objects.all()}
            self.norte, self.sur = sedes['norte'], sedes.get('sur')
            self.cajero = Usuario.objects.get(email='cajero.norte@surtidora-yocoima.test')

            self.cargar_clientes()
            self.cargar_cajas_y_tasas()
            self.cargar_ventas()

        self.stdout.write(self.style.SUCCESS(f'Datos de la Fase 2 cargados en "{tenant}".'))

    def cargar_clientes(self):
        self.clientes = {}
        for nombre, tipo, documento, telefono, email in CLIENTES:
            self.clientes[nombre] = Cliente.objects.create(
                nombre=nombre,
                tipo_cliente=TipoCliente.objects.get(nombre=tipo),
                documento=documento,
                telefono=telefono,
                email=email,
            )

    def cargar_cajas_y_tasas(self):
        ahora = timezone.now()
        self.caja_1 = Caja.objects.create(sede=self.norte, nombre='Caja 1')
        Caja.objects.create(sede=self.norte, nombre='Caja 2')
        # Historial: ayer 36,50; hoy subió a 36,80 (la que rige ahora).
        TasaCambio.objects.create(
            sede=self.norte, tasa=D('36.50'), fuente='BCV', vigente_desde=ahora - timedelta(days=1), usuario=self.cajero
        )
        TasaCambio.objects.create(
            sede=self.norte, tasa=D('36.80'), fuente='BCV', vigente_desde=ahora - timedelta(hours=3), usuario=self.cajero
        )
        if self.sur:
            Caja.objects.create(sede=self.sur, nombre='Caja 1')
            # La Sede Sur usa su propia tasa.
            TasaCambio.objects.create(
                sede=self.sur, tasa=D('38.00'), fuente='propia', vigente_desde=ahora - timedelta(hours=3)
            )

    def producto(self, nombre):
        return Producto.objects.get(nombre=nombre)

    def vender(self, turno, lineas, cliente=None, pagar=None):
        """Registra una venta. `pagar(total, tasa)` arma la lista de pagos."""
        lineas = [(self.producto(nombre), cantidad) for nombre, cantidad in lineas]
        cliente = self.clientes.get(cliente)
        total = cotizar(lineas, self.norte, cliente)
        tasa = TasaCambio.vigente(self.norte).tasa
        return registrar_venta_mostrador(
            turno=turno, usuario=self.cajero, lineas=lineas, pagos=pagar(total, tasa), cliente=cliente
        )

    def cargar_ventas(self):
        # --- Turno 1: se abre, vende y se cierra con 1 USD de faltante.
        turno_1 = abrir_turno(self.caja_1, self.cajero, fondos={'USD': D('20'), 'VES': D('500')})
        self.vender(
            turno_1,
            [('Cacao en polvo 100 g', 2), ('Capuchos para panettone 1 kg', 5)],
            pagar=lambda total, tasa: [efectivo(total)],
        )
        self.vender(
            turno_1,
            [('Caja para tortas blanca 35x35x10', 3), ('Vainilla 300 ml', 1)],
            cliente='María Pérez',
            pagar=lambda total, tasa: [
                {'metodo_pago': 'pago_movil', 'moneda': 'VES', 'monto': redondear(total * tasa), 'referencia': '004512'}
            ],
        )
        self.vender(
            turno_1,
            [('Azúcar pulverizada', 5), ('Maicena', 10)],
            cliente='Dulcería La Abuela',
            pagar=lambda total, tasa: [
                {'metodo_pago': 'zelle', 'moneda': 'USD', 'monto': D('40.00'), 'referencia': 'ZL-8871'},
                {'metodo_pago': 'pago_movil', 'moneda': 'VES', 'monto': redondear((total - 40) * tasa), 'referencia': '004519'},
            ],
        )
        # Paga con un billete de 5 USD y recibe el vuelto.
        self.vender(
            turno_1,
            [('Capacillos blancos N° 10 (paquete de 25)', 4)],
            pagar=lambda total, tasa: [efectivo(5), efectivo(D(5) - total, tipo='vuelto')],
        )
        conteos = {clave: monto for clave, monto in montos_esperados(turno_1).items()}
        conteos[('efectivo', 'USD')] -= 1
        cerrar_turno(turno_1, conteos, observaciones='Faltó 1 USD en efectivo.')

        # --- Turno 2: sigue abierto.
        turno_2 = abrir_turno(self.caja_1, self.cajero, fondos={'USD': D('20')})
        self.vender(
            turno_2,
            [('Capuchos para panettone 1/2 kg', 50)],
            cliente='Panadería El Trigal C.A.',
            pagar=lambda total, tasa: [
                {'metodo_pago': 'transferencia', 'moneda': 'USD', 'monto': total, 'referencia': 'TR-2231'}
            ],
        )

        # Paga en bolívares redondeando hacia arriba y recibe vuelto en bolívares.
        def en_bolivares_con_vuelto(total, tasa):
            entregado = (total * tasa / 100).to_integral_value(rounding='ROUND_CEILING') * 100
            vuelto = calcular_vuelto(total, [('VES', entregado)], tasa=tasa)['vuelto_ves']
            pagos = [efectivo(entregado, moneda='VES')]
            if vuelto:
                pagos.append(efectivo(vuelto, moneda='VES', tipo='vuelto'))
            return pagos

        self.vender(turno_2, [('Nueces 100 g', 2)], pagar=en_bolivares_con_vuelto)


def efectivo(monto, moneda='USD', tipo='cobro'):
    return {'metodo_pago': 'efectivo', 'moneda': moneda, 'monto': redondear(monto), 'tipo': tipo}


def redondear(valor):
    return D(valor).quantize(D('0.01'))
