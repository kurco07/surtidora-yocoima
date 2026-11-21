from datetime import timedelta
from decimal import Decimal

from django.test import Client
from django.utils import timezone

from api.views import datos_tasa
from caja.models import TasaCambio
from catalogo.models import ProductoSede
from inventario.models import Lote
from usuarios.models import Rol, Usuario
from ventas.models import Venta
from ventas.servicios import registrar_venta_mostrador
from ventas.tests import VentaTestCase

D = Decimal


class ApiPanelTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.dueno = Usuario.objects.create_user(
            'dueno@test.com',
            'Dueña',
            'clave-123',
            tenant=self.tenant,
            rol=Rol.objects.get(nombre=Rol.ADMINISTRADOR),
            acceso_todas_sedes=True,
        )
        self.api = Client()

    def vender(self, lineas, pagos, **extra):
        return registrar_venta_mostrador(turno=self.turno, usuario=self.cajero, lineas=lineas, pagos=pagos, **extra)

    def inicio(self, periodo='hoy', usuario=None):
        self.api.force_login(usuario or self.dueno)
        return self.api.get(f'/api/panel/inicio?periodo={periodo}')

    def test_solo_administradores(self):
        self.assertEqual(self.inicio(usuario=self.cajero).status_code, 403)
        self.assertEqual(self.api.get('/api/panel/inicio', HTTP_ACCEPT='application/json').status_code, 403)
        self.assertEqual(self.inicio(periodo='siglo').status_code, 400)

    def test_estadisticas_del_dia(self):
        self.vender([(self.caja_torta, 2)], [self.efectivo('3.00')])
        self.vender([(self.cacao, 1)], [self.efectivo('10.00')])
        datos = self.inicio().json()
        stats = datos['estadisticas']
        self.assertEqual(stats['ventas'], '13.00')
        self.assertEqual(stats['pedidos'], 2)
        self.assertEqual(stats['ticket'], '6.50')
        # Ayer no hubo ventas: no hay variación que calcular.
        self.assertIsNone(stats['ventas_variacion'])
        self.assertEqual(datos['semana'][-1]['total'], '13.00')
        self.assertTrue(datos['semana'][-1]['hoy'])
        self.assertEqual(len(datos['semana']), 7)
        self.assertEqual(datos['recientes'][0]['numero'], 2)
        self.assertEqual(datos['mas_vendidos'][0]['producto'], 'Cacao')

    def test_variacion_contra_ayer_y_canceladas(self):
        ayer = self.vender([(self.caja_torta, 2)], [self.efectivo('3.00')])
        Venta.objects.filter(pk=ayer.pk).update(fecha=timezone.now() - timedelta(days=1))
        self.vender([(self.caja_torta, 4)], [self.efectivo('6.00')])
        cancelada = self.vender([(self.caja_torta, 1)], [self.efectivo('1.50')])
        Venta.objects.filter(pk=cancelada.pk).update(estado=Venta.Estado.CANCELADA)
        stats = self.inicio().json()['estadisticas']
        self.assertEqual(stats['ventas'], '6.00')
        self.assertEqual(stats['ventas_variacion'], 100)
        self.assertEqual(stats['pedidos'], 1)

    def test_alertas_de_stock_y_vencimientos(self):
        ProductoSede.objects.filter(producto=self.cacao).update(stock_minimo=20)
        datos = self.inicio().json()
        self.assertEqual(datos['estadisticas']['bajo_stock'], 1)
        self.assertEqual(datos['bajo_stock'][0]['producto'], 'Cacao')
        self.assertEqual(datos['bajo_stock'][0]['stock'], '8')
        # El lote de cacao que vence en 10 días aparece; el de 90 no.
        vencen = datos['lotes_por_vencer']
        self.assertEqual([(l['producto'], l['dias']) for l in vencen], [('Cacao', 10)])

    def test_lote_agotado_no_alerta_vencimiento(self):
        Lote.objects.filter(pk=self.lote_vence_antes.pk).update(cantidad_actual=0)
        self.assertEqual(self.inicio().json()['lotes_por_vencer'], [])

    def test_numeros_sin_notacion_cientifica(self):
        # Decimal('10.000').normalize() se escribe '1E+1'; la API debe dar '10'.
        ProductoSede.objects.filter(producto=self.cacao).update(stock_minimo=10)
        TasaCambio.objects.create(sede=self.sede, tasa=D('40.0000'), fuente='propia')
        alerta = self.inicio().json()['bajo_stock'][0]
        self.assertEqual(alerta['minimo'], '10')
        self.assertEqual(datos_tasa(self.sede)['tasa'], '40')
