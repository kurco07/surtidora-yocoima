"""Fraccionamiento o reempaque desde Lotes (HU10): saco -> bolsas."""

import json
from decimal import Decimal as D

from django.test import Client

from catalogo.models import Producto, ProductoSede
from inventario.models import Fraccionamiento, Lote, MovimientoInventario
from tenants.models import Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.tests import VentaTestCase


class FraccionamientoTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.bolsa = Producto.objects.create(
            categoria=self.cacao.categoria,
            nombre='Cacao 500 g',
            tipo_venta='unidad',
            unidad_medida='unidad',
            producto_base=self.cacao,
            contenido_neto=500,
            unidad_contenido='g',
        )
        ProductoSede.objects.create(producto=self.bolsa, sede=self.sede)
        self.lote_vence_antes.costo_unitario = D('8')  # $8 el kg
        self.lote_vence_antes.save()
        self.gerente = Usuario.objects.create_user(
            'gerente@test.com', 'Gerente', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.GERENTE)
        )
        UsuarioSede.objects.create(usuario=self.gerente, sede=self.sede)
        self.api = Client()
        self.api.force_login(self.gerente)

    def fraccionar(self, lote=None, **datos):
        lote = lote or self.lote_vence_antes
        cuerpo = {'presentacion': str(self.bolsa.id), 'unidades': '4', **datos}
        return self.api.post(
            f'/api/panel/lotes/{lote.id}/fraccionar', json.dumps(cuerpo), content_type='application/json'
        )

    def test_saco_a_bolsas(self):
        respuesta = self.fraccionar()
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()['consumido'], '2')  # 4 x 500 g = 2 kg
        self.assertStock(self.lote_vence_antes, 1)
        bolsas = Lote.objects.get(producto=self.bolsa)
        self.assertEqual((bolsas.cantidad_actual, bolsas.numero_lote), (D(4), self.lote_vence_antes.numero_lote))
        self.assertEqual(bolsas.fecha_vencimiento, self.lote_vence_antes.fecha_vencimiento)
        self.assertEqual(bolsas.costo_unitario, D('4'))  # medio kg a $8
        hecho = Fraccionamiento.objects.get()
        self.assertEqual(
            sorted(MovimientoInventario.objects.filter(fraccionamiento=hecho).values_list('cantidad', flat=True)),
            [D(-2), D(4)],
        )

    def test_perdida_en_el_proceso_sube_el_costo(self):
        respuesta = self.fraccionar(cantidad_consumida='2.2')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(Lote.objects.get(producto=self.bolsa).costo_unitario, D('4.4'))
        self.assertIn('cantidad_consumida', self.fraccionar(cantidad_consumida='0.5').json()['campos'])

    def test_no_alcanza_el_saco(self):
        respuesta = self.fraccionar(unidades='10')  # 5 kg; el lote tiene 3
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('unidades', respuesta.json()['campos'])
        self.assertIn('unidades', self.fraccionar(unidades='1.5').json()['campos'])

    def test_presentacion_de_otro_producto(self):
        respuesta = self.fraccionar(lote=self.lote_cajas)
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('presentacion', respuesta.json()['campos'])

    def test_lote_de_otra_sede(self):
        sur = Sede.objects.create(nombre='Sur')
        ajeno = self.lote(self.cacao, 5, dias=30, sede=sur)
        self.assertEqual(self.fraccionar(lote=ajeno).status_code, 404)

    def test_lotes_muestra_presentaciones_y_movimientos_la_referencia(self):
        datos = self.api.get(f'/api/panel/lotes?producto={self.cacao.id}').json()
        self.assertEqual(datos['producto']['presentaciones'][0]['consumo_unitario'], '0.5')
        self.fraccionar()
        movimientos = self.api.get('/api/panel/movimientos?tipo=fraccionamientos').json()['movimientos']
        self.assertEqual(len(movimientos), 2)
        self.assertTrue(any('4 uds de Cacao 500 g' in m['referencia'] for m in movimientos))
