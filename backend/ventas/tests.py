from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from caja.models import Caja, TasaCambio, TurnoCaja
from caja.servicios import abrir_turno, cerrar_turno
from catalogo.models import CategoriaProducto, PrecioProducto, Producto, ProductoSede, TipoCliente
from catalogo.tests import CatalogoTestCase
from clientes.models import Cliente
from inventario.models import Lote, MovimientoInventario
from tenants.models import Sede
from usuarios.models import Rol, Usuario

from .models import Venta
from .servicios import calcular_vuelto, registrar_venta_mostrador

D = Decimal


class VentaTestCase(CatalogoTestCase):
    """Una sede con caja, turno abierto, tasa del día y dos productos:
    cacao a granel (dos lotes con distinto vencimiento) y cajas por unidad."""

    def setUp(self):
        super().setUp()
        self.sede = Sede.objects.create(nombre='Norte')
        self.cajero = Usuario.objects.create_user(
            'cajero@test.com', 'Cajero', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.CAJERO)
        )
        self.caja = Caja.objects.create(sede=self.sede, nombre='Caja 1')
        self.turno = abrir_turno(self.caja, self.cajero, fondos={'USD': 20})
        TasaCambio.objects.create(
            sede=self.sede, tasa=D('36.00'), fuente='BCV', vigente_desde=timezone.now() - timedelta(hours=1)
        )
        self.detal = TipoCliente.objects.get(nombre='Detal')
        self.mayor = TipoCliente.objects.get(nombre='Mayorista')
        categoria = CategoriaProducto.objects.create(nombre='General')
        self.cacao = self.producto(categoria, 'Cacao', 'fraccionado', 'kg', detal='10.00', mayor='8.00')
        self.caja_torta = self.producto(categoria, 'Caja para torta', 'unidad', 'unidad', detal='1.50', mayor='1.20')
        self.lote_vence_despues = self.lote(self.cacao, 5, dias=90)
        self.lote_vence_antes = self.lote(self.cacao, 3, dias=10)
        self.lote_cajas = self.lote(self.caja_torta, 50, dias=None)

    def producto(self, categoria, nombre, tipo, unidad, detal, mayor):
        producto = Producto.objects.create(
            categoria=categoria, nombre=nombre, tipo_venta=tipo, unidad_medida=unidad
        )
        ProductoSede.objects.create(producto=producto, sede=self.sede)
        hace_un_dia = timezone.now() - timedelta(days=1)
        for tipo_cliente, precio in [(self.detal, detal), (self.mayor, mayor)]:
            PrecioProducto.objects.create(
                producto=producto, tipo_cliente=tipo_cliente, precio=D(precio), moneda='USD', vigente_desde=hace_un_dia
            )
        return producto

    def lote(self, producto, cantidad, dias, sede=None):
        return Lote.objects.create(
            sede=sede or self.sede,
            producto=producto,
            numero_lote=f'L-{producto.nombre}-{dias}',
            fecha_ingreso=date.today(),
            fecha_vencimiento=date.today() + timedelta(days=dias) if dias else None,
            cantidad_inicial=cantidad,
            cantidad_actual=cantidad,
            costo_unitario=1,
        )

    def vender(self, lineas, pagos, **extra):
        return registrar_venta_mostrador(turno=self.turno, usuario=self.cajero, lineas=lineas, pagos=pagos, **extra)

    def efectivo(self, monto, moneda='USD', tipo='cobro'):
        return {'metodo_pago': 'efectivo', 'moneda': moneda, 'monto': D(monto), 'tipo': tipo}

    def assertStock(self, lote, esperado):
        lote.refresh_from_db()
        self.assertEqual(lote.cantidad_actual, D(esperado))


class RegistrarVentaTest(VentaTestCase):
    def test_venta_simple_descuenta_stock_y_registra_movimiento(self):
        venta = self.vender([(self.caja_torta, 2)], [self.efectivo('3.00')])
        self.assertEqual(venta.numero, 1)
        self.assertEqual(venta.estado, Venta.Estado.COMPLETADA)
        self.assertEqual(venta.total, D('3.00'))
        self.assertEqual(venta.tipo_cliente, self.detal)
        self.assertEqual(venta.tasa_cambio_aplicada, D('36.00'))
        self.assertStock(self.lote_cajas, 48)
        movimiento = MovimientoInventario.objects.get(venta=venta)
        self.assertEqual(movimiento.cantidad, D(-2))

    def test_fefo_sale_primero_el_lote_que_vence_antes(self):
        venta = self.vender([(self.cacao, D('4.5'))], [self.efectivo('45.00')])
        # 3 kg del lote que vence antes y 1,5 kg del otro: dos líneas.
        self.assertStock(self.lote_vence_antes, 0)
        self.assertStock(self.lote_vence_despues, D('3.5'))
        self.assertEqual(
            sorted((d.lote_id, d.cantidad) for d in venta.detalles.all()),
            sorted([(self.lote_vence_antes.id, D(3)), (self.lote_vence_despues.id, D('1.5'))]),
        )
        self.assertEqual(venta.total, D('45.00'))

    def test_stock_insuficiente_no_guarda_nada(self):
        with self.assertRaises(ValidationError):
            self.vender([(self.caja_torta, 1), (self.cacao, 9)], [self.efectivo('91.50')])
        self.assertEqual(Venta.objects.count(), 0)
        self.assertStock(self.lote_cajas, 50)
        self.assertStock(self.lote_vence_antes, 3)

    def test_numeracion_por_sede(self):
        sur = Sede.objects.create(nombre='Sur')
        ProductoSede.objects.create(producto=self.caja_torta, sede=sur)
        self.lote(self.caja_torta, 10, dias=None, sede=sur)
        cajero_sur = Usuario.objects.create_user(
            'sur@test.com', 'Sur', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.CAJERO)
        )
        turno_sur = abrir_turno(Caja.objects.create(sede=sur, nombre='Caja 1'), cajero_sur)
        norte_1 = self.vender([(self.caja_torta, 1)], [self.efectivo('1.50')])
        norte_2 = self.vender([(self.caja_torta, 1)], [self.efectivo('1.50')])
        sur_1 = registrar_venta_mostrador(
            turno=turno_sur, usuario=cajero_sur, lineas=[(self.caja_torta, 1)], pagos=[self.efectivo('1.50')]
        )
        self.assertEqual((norte_1.numero, norte_2.numero, sur_1.numero), (1, 2, 1))

    def test_pago_mixto_dolares_y_bolivares(self):
        # Total 15 USD: 10 USD en efectivo + 180 Bs (5 USD a 36) por pago móvil.
        venta = self.vender(
            [(self.caja_torta, 10)],
            [self.efectivo('10.00'), {'metodo_pago': 'pago_movil', 'moneda': 'VES', 'monto': D('180.00'), 'referencia': '0123'}],
        )
        bolivares = venta.pagos.get(moneda='VES')
        self.assertEqual(bolivares.monto_usd, D('5.00'))
        self.assertEqual(bolivares.tasa_cambio_aplicada, D('36.00'))
        self.assertEqual(venta.total_pagado(), D('15.00'))

    def test_vuelto(self):
        # Total 13,50: paga con 20 USD y recibe 6,50 de vuelto.
        venta = self.vender(
            [(self.caja_torta, 9)], [self.efectivo('20.00'), self.efectivo('6.50', tipo='vuelto')]
        )
        self.assertEqual(venta.total_pagado(), D('13.50'))

    def test_pagos_que_no_cuadran(self):
        with self.assertRaisesMessage(ValidationError, 'Faltan'):
            self.vender([(self.caja_torta, 2)], [self.efectivo('2.00')])
        with self.assertRaisesMessage(ValidationError, 'registra el vuelto'):
            self.vender([(self.caja_torta, 2)], [self.efectivo('5.00')])

    def test_calcular_vuelto(self):
        resultado = calcular_vuelto(D('13.50'), [('USD', 10), ('VES', 180)], tasa=D('36'))
        self.assertEqual(resultado['vuelto_usd'], D('1.50'))
        self.assertEqual(resultado['vuelto_ves'], D('54.00'))
        self.assertEqual(calcular_vuelto(D('13.50'), [('USD', 10)])['faltante_usd'], D('3.50'))

    def test_precio_mayorista_solo_para_cliente_mayorista(self):
        mayorista = Cliente.objects.create(nombre='Dulces Ana', tipo_cliente=self.mayor, documento='J-1')
        venta = self.vender([(self.caja_torta, 10)], [self.efectivo('12.00')], cliente=mayorista)
        self.assertEqual(venta.tipo_cliente, self.mayor)
        self.assertEqual(venta.detalles.get().precio_unitario, D('1.20'))
        sin_cliente = self.vender([(self.caja_torta, 10)], [self.efectivo('15.00')])
        self.assertEqual(sin_cliente.detalles.get().precio_unitario, D('1.50'))

    def test_producto_por_unidad_no_acepta_decimales(self):
        with self.assertRaisesMessage(ValidationError, 'entera'):
            self.vender([(self.caja_torta, D('1.5'))], [self.efectivo('2.25')])

    def test_producto_no_disponible_en_la_sede(self):
        ProductoSede.objects.filter(producto=self.caja_torta).update(disponible=False)
        with self.assertRaisesMessage(ValidationError, 'no está disponible'):
            self.vender([(self.caja_torta, 1)], [self.efectivo('1.50')])

    def test_turno_de_otro_cajero_o_cerrado(self):
        otro = Usuario.objects.create_user(
            'otro@test.com', 'Otro', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.CAJERO)
        )
        with self.assertRaisesMessage(ValidationError, 'otro cajero'):
            registrar_venta_mostrador(
                turno=self.turno, usuario=otro, lineas=[(self.caja_torta, 1)], pagos=[self.efectivo('1.50')]
            )
        cerrar_turno(self.turno, {})
        with self.assertRaisesMessage(ValidationError, 'cerrado'):
            self.vender([(self.caja_torta, 1)], [self.efectivo('1.50')])

    def test_bolivares_sin_tasa(self):
        TasaCambio.objects.all().delete()
        with self.assertRaisesMessage(ValidationError, 'tasa'):
            self.vender([(self.caja_torta, 1)], [{'metodo_pago': 'pago_movil', 'moneda': 'VES', 'monto': D('54')}])

    def test_venta_ecommerce_necesita_cliente(self):
        self.assertRechaza(
            lambda: Venta.objects.create(sede=self.sede, canal='ecommerce', tipo_cliente=self.detal)
        )

    def test_venta_mostrador_necesita_turno(self):
        self.assertRechaza(
            lambda: Venta.objects.create(sede=self.sede, canal='mostrador', tipo_cliente=self.detal)
        )


class CajaTest(VentaTestCase):
    def test_un_turno_abierto_por_caja_y_por_cajero(self):
        otro = Usuario.objects.create_user(
            'otro@test.com', 'Otro', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.CAJERO)
        )
        with self.assertRaises((IntegrityError, ValidationError)), transaction.atomic():
            abrir_turno(self.caja, otro)
        with self.assertRaises((IntegrityError, ValidationError)), transaction.atomic():
            abrir_turno(Caja.objects.create(sede=self.sede, nombre='Caja 2'), self.cajero)

    def test_varias_cajas_abiertas_en_la_misma_sede(self):
        otro = Usuario.objects.create_user(
            'otro@test.com', 'Otro', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.CAJERO)
        )
        abrir_turno(Caja.objects.create(sede=self.sede, nombre='Caja 2'), otro)
        self.assertEqual(TurnoCaja.objects.filter(estado='abierto').count(), 2)

    def test_cierre_con_cuadre_multimoneda(self):
        # Fondo 20 USD. Venta 1: 15 USD = 10 efectivo + 180 Bs pago móvil.
        # Venta 2: 3 USD, paga 5 y recibe 2 de vuelto.
        self.vender(
            [(self.caja_torta, 10)],
            [self.efectivo('10.00'), {'metodo_pago': 'pago_movil', 'moneda': 'VES', 'monto': D('180.00')}],
        )
        self.vender([(self.caja_torta, 2)], [self.efectivo('5.00'), self.efectivo('2.00', tipo='vuelto')])
        turno = cerrar_turno(
            self.turno,
            {('efectivo', 'USD'): D('32.00'), ('pago_movil', 'VES'): D('180.00')},
            observaciones='Faltó 1 USD',
        )
        self.assertEqual(turno.estado, TurnoCaja.Estado.CERRADO)
        self.assertIsNotNone(turno.fecha_cierre)
        efectivo = turno.detalles.get(metodo_pago='efectivo', moneda='USD')
        # 20 de fondo + 10 + 5 − 2 = 33 esperados; se contaron 32.
        self.assertEqual(efectivo.monto_esperado, D('33.00'))
        self.assertEqual(efectivo.diferencia, D('-1.00'))
        self.assertEqual(turno.detalles.get(metodo_pago='pago_movil').diferencia, D('0.00'))

    def test_tasa_vigente_por_sede(self):
        sur = Sede.objects.create(nombre='Sur')
        TasaCambio.objects.create(sede=sur, tasa=D('40'), fuente='propia')
        TasaCambio.objects.create(sede=self.sede, tasa=D('37'), fuente='BCV')
        self.assertEqual(TasaCambio.vigente(self.sede).tasa, D('37'))
        self.assertEqual(TasaCambio.vigente(sur).tasa, D('40'))
        hace_media_hora = timezone.now() - timedelta(minutes=30)
        self.assertEqual(TasaCambio.vigente(self.sede, hace_media_hora).tasa, D('36'))


class ClienteTest(VentaTestCase):
    def test_documento_se_normaliza_y_no_se_repite(self):
        cliente = Cliente.objects.create(nombre='Ana', tipo_cliente=self.detal, documento='v-12.345.678')
        self.assertEqual(cliente.documento, 'V-12345678')
        self.assertRechaza(
            lambda: Cliente.objects.create(nombre='Otra', tipo_cliente=self.detal, documento='V-12345678')
        )

    def test_clientes_sin_documento_ni_email(self):
        Cliente.objects.create(nombre='Casual 1', tipo_cliente=self.detal)
        Cliente.objects.create(nombre='Casual 2', tipo_cliente=self.detal)
