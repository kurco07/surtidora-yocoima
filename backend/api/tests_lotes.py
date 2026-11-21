"""Lotes y vencimientos en el panel: ver por sede y recibir mercancía (HU3)."""

import json
from datetime import date, timedelta

from django.test import Client

from catalogo.models import ProductoSede
from inventario.models import Lote, MovimientoInventario
from proveedores.models import Proveedor
from tenants.models import Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.tests import VentaTestCase


class LotesPanelTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.sur = Sede.objects.create(nombre='Sur')
        ProductoSede.objects.create(producto=self.cacao, sede=self.sur)
        self.lote_sur = self.lote(self.cacao, 7, dias=200, sede=self.sur)
        self.proveedor = Proveedor.objects.create(nombre='Molinos Andina')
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

    def ver(self, usuario, **parametros):
        self.api.force_login(usuario)
        consulta = '&'.join(f'{k}={v}' for k, v in parametros.items())
        return self.api.get(f'/api/panel/lotes?{consulta}')

    def recibir(self, usuario, **datos):
        self.api.force_login(usuario)
        cuerpo = {
            'producto': str(self.cacao.id),
            'sede': str(self.sede.id),
            'cantidad': '5',
            'costo_unitario': '7.80',
            'fecha_ingreso': date.today().isoformat(),
            'fecha_vencimiento': (date.today() + timedelta(days=60)).isoformat(),
            'proveedor': str(self.proveedor.id),
            **datos,
        }
        return self.api.post('/api/panel/lotes', json.dumps(cuerpo), content_type='application/json')

    def test_lotes_de_un_producto_en_orden_fefo(self):
        datos = self.ver(self.dueno, producto=self.cacao.id).json()
        numeros = [l['numero'] for l in datos['lotes']]
        self.assertEqual(numeros, ['L-Cacao-10', 'L-Cacao-90', 'L-Cacao-200'])
        # El que vence antes en cada sede es el que se usa primero.
        self.assertEqual([l['fefo'] for l in datos['lotes']], [True, False, True])
        self.assertEqual(datos['lotes'][0]['estado'], 'por_vencer')
        self.assertEqual(datos['producto']['estadisticas']['stock'], '15')
        self.assertEqual(datos['producto']['estadisticas']['por_vencer'], 1)

    def test_gerente_solo_ve_lotes_de_su_sede(self):
        datos = self.ver(self.gerente, producto=self.cacao.id).json()
        self.assertEqual({l['sede'] for l in datos['lotes']}, {'Norte'})
        self.assertEqual(datos['producto']['estadisticas']['stock'], '8')
        self.assertEqual(self.ver(self.gerente, sede=self.sur.id).status_code, 403)

    def test_vista_general_y_sugeridos(self):
        datos = self.ver(self.dueno).json()
        self.assertIsNone(datos['producto'])
        self.assertEqual(len(datos['lotes']), 4)
        self.assertEqual(datos['sugeridos'][0]['nombre'], 'Cacao')
        self.assertEqual(datos['sugeridos'][0]['motivo'], 'por_vencer')

    def test_recibir_crea_lote_y_movimiento(self):
        respuesta = self.recibir(self.gerente)
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        lote = Lote.objects.get(pk=respuesta.json()['id'])
        self.assertEqual(lote.cantidad_actual, 5)
        self.assertEqual(lote.proveedor, self.proveedor)
        self.assertTrue(lote.numero_lote.startswith('CAC-'))
        movimiento = MovimientoInventario.objects.get(lote=lote)
        self.assertEqual((movimiento.tipo_movimiento, movimiento.cantidad, movimiento.usuario), ('entrada', 5, self.gerente))

    def test_gerente_no_recibe_en_otra_sede(self):
        respuesta = self.recibir(self.gerente, sede=str(self.sur.id))
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('sede', respuesta.json()['campos'])

    def test_validaciones(self):
        manana = (date.today() + timedelta(days=1)).isoformat()
        campos = self.recibir(
            self.dueno, cantidad='0', fecha_ingreso=manana, costo_unitario='-1', proveedor='no-es-uuid'
        ).json()['campos']
        self.assertEqual(set(campos), {'cantidad', 'fecha_ingreso', 'costo_unitario', 'proveedor'})
        # Por unidad no se aceptan fracciones.
        campos = self.recibir(self.dueno, producto=str(self.caja_torta.id), cantidad='1.5').json()['campos']
        self.assertIn('cantidad', campos)
        # Vence antes de entrar.
        campos = self.recibir(self.dueno, fecha_vencimiento=date.today().isoformat()).json()['campos']
        self.assertIn('fecha_vencimiento', campos)

    def test_producto_no_habilitado_en_la_sede(self):
        respuesta = self.recibir(self.dueno, producto=str(self.caja_torta.id), sede=str(self.sur.id), cantidad='3')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('no está habilitado', respuesta.json()['detalle'])

    def test_cajero_no_entra(self):
        self.assertEqual(self.ver(self.cajero).status_code, 403)
