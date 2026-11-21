"""Configuración del panel: datos del negocio, tienda online, quién atiende
los pedidos (cajero / área de despacho) y tasa del día por sede."""

import json
from decimal import Decimal as D

from django.test import Client

from caja.models import TasaCambio
from clientes.models import Cliente
from tenants.models import ConfiguracionTienda, Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.models import DetalleVenta, Pago, Venta
from ventas.tests import VentaTestCase


class ConfiguracionTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.sur = Sede.objects.create(nombre='Sur')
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

    def guardar(self, usuario, **datos):
        self.api.force_login(usuario)
        return self.api.put('/api/panel/configuracion', json.dumps(datos), content_type='application/json')

    def test_admin_guarda_negocio_y_tienda(self):
        respuesta = self.guardar(
            self.dueno, nombre='Surtidora Yocoima, C.A.', telefono='0286-555-0100', costo_delivery='2.5',
            pago_movil='0412-1234567 Banesco', delivery_activo=True,
        )
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()
        self.assertEqual(datos['negocio']['nombre'], 'Surtidora Yocoima, C.A.')
        self.assertEqual(datos['tienda']['costo_delivery'], '2.5')
        self.assertIn('costo_delivery', self.guardar(self.dueno, costo_delivery='-1').json()['campos'])

    def test_gerente_solo_ve_y_registra_tasas_de_su_sede(self):
        self.api.force_login(self.gerente)
        datos = self.api.get('/api/panel/configuracion').json()
        self.assertFalse(datos['puede_editar'])
        self.assertNotIn('tienda', datos)
        self.assertEqual([s['nombre'] for s in datos['tasas']], ['Norte'])
        self.assertEqual(self.guardar(self.gerente, nombre='X').status_code, 403)
        respuesta = self.api.post(
            '/api/panel/configuracion/tasa', json.dumps({'sede': str(self.sede.id), 'tasa': '38.5', 'fuente': 'BCV'}),
            content_type='application/json',
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(TasaCambio.vigente(self.sede).tasa, D('38.5'))
        otra = self.api.post(
            '/api/panel/configuracion/tasa', json.dumps({'sede': str(self.sur.id), 'tasa': '40'}),
            content_type='application/json',
        )
        self.assertEqual(otra.status_code, 400)

    def test_cajero_atiende_pedidos_solo_si_se_permite(self):
        self.api.force_login(self.cajero)
        self.assertEqual(self.api.get('/api/panel/pedidos').status_code, 403)
        self.assertFalse(self.api.get('/api/auth/yo').json()['puede_gestionar_pedidos'])
        self.guardar(self.dueno, cajero_aprueba_pedidos=True)
        self.api.force_login(self.cajero)
        self.assertEqual(self.api.get('/api/panel/pedidos').status_code, 200)
        self.assertTrue(self.api.get('/api/auth/yo').json()['puede_gestionar_pedidos'])
        self.assertEqual(self.api.get('/api/panel/inicio').status_code, 403)  # el resto del panel no

    def test_apagar_despacho(self):
        encargado = self.crear('despacho@test.com', Rol.ENCARGADO_DESPACHO, sedes=[self.sede])
        campos = self.guardar(self.dueno, despacho_activo=False).json()['campos']
        self.assertIn('despacho@test.com', campos['despacho_activo'])
        encargado.is_active = False
        encargado.save()
        self.assertEqual(self.guardar(self.dueno, despacho_activo=False).status_code, 200)

        self.api.force_login(self.dueno)
        roles = [r['nombre'] for r in self.api.get('/api/panel/personal').json()['roles']]
        self.assertNotIn(Rol.ENCARGADO_DESPACHO, roles)
        nuevo = {'nombre': 'X', 'email': 'x@test.com', 'rol': Rol.ENCARGADO_DESPACHO, 'sedes': [str(self.sede.id)]}
        respuesta = self.api.post('/api/panel/personal', json.dumps(nuevo), content_type='application/json')
        self.assertIn('rol', respuesta.json()['campos'])

        encargado.is_active = True
        encargado.save()
        self.api.force_login(encargado)
        self.assertEqual(self.api.get('/api/panel/pedidos').status_code, 403)

    def test_flujo_corto_sin_despacho(self):
        self.guardar(self.dueno, despacho_activo=False)
        cliente = Cliente.objects.create(tipo_cliente=self.detal, nombre='Vale', email='v@c.com')
        venta = Venta.objects.create(
            sede=self.sede, canal='ecommerce', estado='pendiente', tipo_entrega='delivery', cliente=cliente,
            tipo_cliente=self.detal, direccion_entrega=cliente.direcciones.create(direccion='Av'),
            subtotal=D('3'), total=D('3'),
        )
        DetalleVenta.objects.create(venta=venta, producto=self.caja_torta, cantidad=D(2), precio_unitario=D('1.50'))
        Pago.objects.create(venta=venta, metodo_pago='zelle', moneda='USD', monto=D('3'), comprobante_url='x.png')

        def accion(nombre):
            return self.api.post(
                f'/api/panel/pedidos/{venta.id}/accion', json.dumps({'accion': nombre}), content_type='application/json'
            )

        self.api.force_login(self.dueno)
        datos = accion('aprobar').json()
        self.assertEqual([a['id'] for a in datos['acciones']], ['listo', 'cancelar'])
        datos = accion('listo').json()
        self.assertEqual([a['id'] for a in datos['acciones']], ['entregado', 'cancelar'])
        self.assertEqual(accion('en_camino').status_code, 409)
        self.assertEqual(accion('entregado').json()['estado'], 'entregado')
        self.assertTrue(ConfiguracionTienda.objects.exists())
