"""Movimientos de inventario y ajustes manuales en el panel (HU11)."""

import json
from decimal import Decimal as D

from django.test import Client

from catalogo.models import ProductoSede
from inventario.models import Merma, MovimientoInventario
from tenants.models import Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.tests import VentaTestCase


class MovimientosPanelTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.vender([(self.cacao, 1)], [self.efectivo('10.00')])
        self.sur = Sede.objects.create(nombre='Sur')
        ProductoSede.objects.create(producto=self.cacao, sede=self.sur)
        self.lote_sur = self.lote(self.cacao, 7, dias=200, sede=self.sur)
        MovimientoInventario.objects.create(lote=self.lote_sur, tipo_movimiento='entrada', cantidad=7)
        self.dueno = self.crear('dueno@test.com', Rol.ADMINISTRADOR, todas=True)
        self.gerente = self.crear('gerente@test.com', Rol.GERENTE, sedes=[self.sede])
        self.api = Client()

    def crear(self, email, rol, todas=False, sedes=()):
        usuario = Usuario.objects.create_user(
            email, email, 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=rol), acceso_todas_sedes=todas
        )
        for sede in sedes:
            UsuarioSede.objects.create(usuario=usuario, sede=sede)
        return usuario

    def listar(self, usuario, consulta=''):
        self.api.force_login(usuario)
        return self.api.get(f'/api/panel/movimientos?{consulta}')

    def ajustar(self, usuario, **datos):
        self.api.force_login(usuario)
        cuerpo = {'lote': str(self.lote_vence_antes.id), 'cantidad': '1', **datos}
        return self.api.post('/api/panel/movimientos/ajuste', json.dumps(cuerpo), content_type='application/json')

    def test_lista_con_referencias(self):
        datos = self.listar(self.dueno).json()
        venta = next(m for m in datos['movimientos'] if m['tipo'] == 'venta')
        self.assertEqual((venta['cantidad'], venta['unidad']), ('-1', 'kg'))
        self.assertTrue(venta['referencia'].startswith('Venta #'))
        self.assertEqual(datos['estadisticas']['ventas_hoy'], 1)
        self.assertEqual({m['sede'] for m in datos['movimientos']}, {'Norte', 'Sur'})

    def test_filtros_y_sedes_del_gerente(self):
        datos = self.listar(self.gerente).json()
        self.assertEqual({m['sede'] for m in datos['movimientos']}, {'Norte'})
        solo_entradas = self.listar(self.dueno, 'tipo=entradas').json()
        self.assertEqual({m['tipo'] for m in solo_entradas['movimientos']}, {'entrada'})
        self.assertEqual(self.listar(self.gerente, f'sede={self.sur.id}').status_code, 403)

    def test_merma_baja_el_lote(self):
        respuesta = self.ajustar(self.gerente, tipo='merma', causa='vencido', cantidad='2')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()['referencia'], 'Merma: vencido')
        self.assertStock(self.lote_vence_antes, 0)  # tenía 3, la venta sacó 1
        merma = Merma.objects.get()
        self.assertEqual((merma.cantidad, merma.usuario), (D(2), self.gerente))
        self.assertEqual(MovimientoInventario.objects.get(merma=merma).cantidad, D(-2))

    def test_correccion_suma_o_resta_con_motivo(self):
        sin_motivo = self.ajustar(self.dueno, tipo='correccion', direccion='entrada')
        self.assertIn('observaciones', sin_motivo.json()['campos'])
        respuesta = self.ajustar(self.dueno, tipo='correccion', direccion='entrada', cantidad='0.5', observaciones='Conteo')
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.json()['referencia'], 'Motivo: Conteo')
        self.assertStock(self.lote_vence_antes, '2.5')

    def test_no_saca_mas_de_lo_que_hay(self):
        respuesta = self.ajustar(self.dueno, tipo='merma', causa='dañado', cantidad='5')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('cantidad', respuesta.json()['campos'])
        self.assertStock(self.lote_vence_antes, 2)

    def test_gerente_no_ajusta_lote_de_otra_sede(self):
        respuesta = self.ajustar(self.gerente, lote=str(self.lote_sur.id), tipo='merma', causa='vencido')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('lote', respuesta.json()['campos'])
