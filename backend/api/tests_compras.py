"""Proveedores y órdenes de compra: crear, aprobar (solo administrador),
recibir (crea los lotes) y sugerencias de reposición por reglas."""

import json
from datetime import date, timedelta
from decimal import Decimal as D

from django.test import Client

from inventario.models import Lote, MovimientoInventario
from proveedores.models import OrdenCompra, Proveedor
from tenants.models import Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.tests import VentaTestCase


class ComprasTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.proveedor = Proveedor.objects.create(nombre='Molinos Andina', entrega_estimada='48 horas')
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

    def enviar(self, usuario, metodo, ruta, datos=None):
        self.api.force_login(usuario)
        if metodo == 'get':
            return self.api.get(f'/api/panel/{ruta}')
        return getattr(self.api, metodo)(f'/api/panel/{ruta}', json.dumps(datos or {}), content_type='application/json')

    def nueva_orden(self, usuario):
        datos = {
            'proveedor': str(self.proveedor.id),
            'sede': str(self.sede.id),
            'lineas': [
                {'producto': str(self.cacao.id), 'cantidad': '10', 'costo_unitario': '6.5'},
                {'producto': str(self.caja_torta.id), 'cantidad': '100', 'costo_unitario': '0.8'},
            ],
        }
        return self.enviar(usuario, 'post', 'compras', datos)

    def accion(self, usuario, orden, accion, comentario=None):
        return self.enviar(usuario, 'post', f"compras/{orden['id']}/accion", {'accion': accion, 'comentario': comentario})

    # --- Proveedores ---
    def test_proveedores_admin_edita_gerente_consulta(self):
        respuesta = self.enviar(self.dueno, 'post', 'proveedores', {'nombre': 'Cacao del Sur', 'forma_pago': 'Crédito 15 días'})
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(self.enviar(self.gerente, 'post', 'proveedores', {'nombre': 'X'}).status_code, 403)
        datos = self.enviar(self.gerente, 'get', 'proveedores').json()
        self.assertFalse(datos['puede_editar'])
        self.assertEqual(datos['estadisticas']['total'], 2)

    def test_eliminar_proveedor_con_historial_pide_desactivar(self):
        self.lote_cajas.proveedor = self.proveedor
        self.lote_cajas.save()
        respuesta = self.enviar(self.dueno, 'delete', f'proveedores/{self.proveedor.id}')
        self.assertEqual(respuesta.status_code, 409)
        datos = self.enviar(self.dueno, 'get', f'proveedores/{self.proveedor.id}').json()
        self.assertEqual(datos['productos'], ['Caja para torta'])

    # --- Órdenes ---
    def test_gerente_pide_y_solo_el_admin_aprueba(self):
        respuesta = self.nueva_orden(self.gerente)
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        orden = respuesta.json()
        self.assertEqual((orden['codigo'], orden['total'], orden['estado']), ('OC-0001', '145.00', 'borrador'))
        self.assertEqual(set(orden['acciones']), {'enviar', 'editar', 'cancelar'})
        orden = self.accion(self.gerente, orden, 'enviar').json()
        self.assertEqual(orden['estado'], 'pendiente')
        self.assertEqual(self.accion(self.gerente, orden, 'aprobar').status_code, 409)
        self.assertIn('comentario', self.accion(self.dueno, orden, 'rechazar').json()['campos'])
        orden = self.accion(self.dueno, orden, 'aprobar', 'OK').json()
        self.assertEqual((orden['estado'], orden['revisada_por']), ('aprobada', 'dueno@test.com'))

    def test_recibir_crea_lotes_y_sube_el_stock(self):
        orden = self.nueva_orden(self.dueno).json()
        self.accion(self.dueno, orden, 'aprobar')
        lineas = {linea['nombre']: linea['id'] for linea in orden['lineas']}
        vence = (date.today() + timedelta(days=90)).isoformat()
        datos = {
            'lineas': [
                {'detalle': lineas['Cacao'], 'cantidad': '8', 'fecha_vencimiento': vence, 'numero_lote': 'mol-77'},
                {'detalle': lineas['Caja para torta'], 'cantidad': '0'},  # no llegó
            ]
        }
        respuesta = self.enviar(self.gerente, 'post', f"compras/{orden['id']}/recibir", datos)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(respuesta.json()['estado'], 'recibida')
        lote = Lote.objects.get(numero_lote='MOL-77')
        self.assertEqual((lote.cantidad_actual, lote.costo_unitario, lote.proveedor), (D(8), D('6.5'), self.proveedor))
        self.assertTrue(MovimientoInventario.objects.filter(lote=lote, tipo_movimiento='entrada').exists())
        self.assertEqual(Lote.objects.filter(producto=self.caja_torta).count(), 1)  # solo el de la prueba base

    def test_no_se_recibe_sin_aprobar(self):
        orden = self.nueva_orden(self.gerente).json()
        datos = {'lineas': [{'detalle': orden['lineas'][0]['id'], 'cantidad': '1'}]}
        self.assertEqual(self.enviar(self.gerente, 'post', f"compras/{orden['id']}/recibir", datos).status_code, 400)

    def test_gerente_no_ve_ordenes_de_otra_sede(self):
        sur = Sede.objects.create(nombre='Sur')
        orden = OrdenCompra.objects.create(proveedor=self.proveedor, sede=sur, solicitada_por=self.dueno)
        self.assertEqual(self.enviar(self.gerente, 'get', f'compras/{orden.id}').status_code, 404)

    def test_sugerencias_por_consumo(self):
        # Se venden 2 kg de cacao: quedan 6 kg; con un mínimo de 10 hay que reponer.
        self.cacao.stock_minimo = D('10')
        self.cacao.save()
        self.lote_vence_antes.proveedor = self.proveedor
        self.lote_vence_antes.save()
        self.vender([(self.cacao, 2)], [self.efectivo('20.00')])
        datos = self.enviar(self.dueno, 'get', 'compras').json()
        cacao = next(s for s in datos['sugerencias'] if s['producto'] == 'Cacao')
        self.assertEqual((cacao['stock'], cacao['proveedor']), ('6', 'Molinos Andina'))
        self.assertEqual(cacao['cantidad'], '14')  # objetivo 2 x mínimo (20) - stock (6)
