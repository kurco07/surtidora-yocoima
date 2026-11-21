"""Bandeja de pedidos (HU17): aprobar/rechazar pagos, avanzar estados,
cancelar con devolución de stock y cobrar en el POS al retirar."""

import json
from decimal import Decimal as D

from django.test import Client

from caja.servicios import montos_esperados
from catalogo.models import ProductoSede
from clientes.models import Cliente
from inventario.models import MovimientoInventario
from tenants.models import Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.models import DetalleVenta, Pago, Venta
from ventas.tests import VentaTestCase


class PedidosPanelTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.cliente = Cliente.objects.create(tipo_cliente=self.detal, nombre='Valeria', email='vale@correo.com')
        self.encargado = self.crear('despacho@test.com', Rol.ENCARGADO_DESPACHO, [self.sede])
        self.api = Client()
        self.api.force_login(self.encargado)

    def crear(self, email, rol, sedes):
        usuario = Usuario.objects.create_user(email, email, 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=rol))
        for sede in sedes:
            UsuarioSede.objects.create(usuario=usuario, sede=sede)
        return usuario

    def pedido(self, *, pagar_al_retirar=False, tipo_entrega='retiro_tienda', sede=None):
        """Un pedido online pendiente: 2 kg de cacao ($10) y 4 cajas ($1.50)."""
        venta = Venta.objects.create(
            sede=sede or self.sede, canal='ecommerce', estado='pendiente', tipo_entrega=tipo_entrega,
            cliente=self.cliente, tipo_cliente=self.detal, pagar_al_retirar=pagar_al_retirar,
            direccion_entrega=self.cliente.direcciones.create(direccion='Av. 1') if tipo_entrega == 'delivery' else None,
            tasa_cambio_aplicada=D('36'), subtotal=D('26'), total=D('26'),
        )
        DetalleVenta.objects.create(venta=venta, producto=self.cacao, cantidad=D(2), precio_unitario=D('10'))
        DetalleVenta.objects.create(venta=venta, producto=self.caja_torta, cantidad=D(4), precio_unitario=D('1.50'))
        if not pagar_al_retirar:
            Pago.objects.create(
                venta=venta, metodo_pago='pago_movil', moneda='VES', monto=D('936'), tasa_cambio_aplicada=D('36'),
                referencia='123', comprobante_url='comprobantes/x.png',
            )
        return venta

    def accion(self, venta, accion, motivo=None, usuario=None):
        self.api.force_login(usuario or self.encargado)
        return self.api.post(
            f'/api/panel/pedidos/{venta.id}/accion', json.dumps({'accion': accion, 'motivo': motivo}),
            content_type='application/json',
        )

    def test_encargado_ve_la_bandeja_pero_no_el_resto_del_panel(self):
        self.pedido()
        datos = self.api.get('/api/panel/pedidos').json()
        self.assertEqual(datos['estadisticas']['pendientes'], 1)
        self.assertEqual(datos['pedidos'][0]['estado_texto'], 'Pago por verificar')
        self.assertEqual(self.api.get('/api/panel/pedidos/pendientes').json(), {'pendientes': 1})
        self.assertEqual(self.api.get('/api/panel/inicio').status_code, 403)
        self.assertEqual(self.api.get('/api/panel/productos').status_code, 403)
        self.assertTrue(self.api.get('/api/auth/yo').json()['puede_gestionar_pedidos'])

    def test_aprobar_descuenta_stock_fefo_y_valida_el_pago(self):
        venta = self.pedido()
        respuesta = self.accion(venta, 'aprobar')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()
        self.assertEqual(datos['estado'], 'aprobado')
        self.assertEqual({a['id'] for a in datos['acciones']}, {'empaque', 'listo', 'cancelar'})
        self.assertTrue(datos['pago']['validado'])
        self.assertStock(self.lote_vence_antes, 1)  # FEFO: sale primero del que vence antes
        self.assertStock(self.lote_cajas, 46)
        self.assertEqual(datos['total'], '26.00')
        self.assertTrue(all(l['lote'] for l in datos['lineas']))

    def test_aprobar_sin_stock_no_cambia_nada(self):
        venta = self.pedido()
        self.lote_cajas.cantidad_actual = 1
        self.lote_cajas.save()
        respuesta = self.accion(venta, 'aprobar')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('Stock insuficiente', respuesta.json()['detalle'])
        venta.refresh_from_db()
        self.assertEqual(venta.estado, 'pendiente')
        self.assertStock(self.lote_vence_antes, 3)

    def test_rechazar_pide_motivo(self):
        venta = self.pedido()
        self.assertIn('motivo', self.accion(venta, 'rechazar').json()['campos'])
        datos = self.accion(venta, 'rechazar', 'El pago no llegó').json()
        self.assertEqual(datos['estado'], 'cancelada')
        self.assertEqual(datos['motivo_cancelacion'], 'El pago no llegó')
        self.assertIn('Rechazado por', datos['historial'][-1])  # quién, solo para el personal
        self.assertIsNone(datos['observaciones'])  # la nota del cliente no se toca

    def test_flujo_delivery_y_cancelar_devuelve_stock(self):
        venta = self.pedido(tipo_entrega='delivery')
        for paso in ['aprobar', 'empaque', 'listo', 'en_camino']:
            self.assertEqual(self.accion(venta, paso).status_code, 200, paso)
        self.assertEqual(self.accion(venta, 'cancelar', 'Cliente no estaba').json()['estado'], 'cancelada')
        self.assertStock(self.lote_vence_antes, 3)
        self.assertStock(self.lote_cajas, 50)
        self.assertEqual(MovimientoInventario.objects.filter(venta=venta, tipo_movimiento='ajuste').count(), 2)

    def test_retiro_pagado_online_se_entrega(self):
        venta = self.pedido()
        for paso in ['aprobar', 'listo', 'entregado']:
            self.assertEqual(self.accion(venta, paso).status_code, 200, paso)
        # Una acción que ya no corresponde
        self.assertEqual(self.accion(venta, 'cancelar', 'x').status_code, 409)

    def test_pagar_al_retirar_se_cobra_en_el_pos_y_entra_al_arqueo(self):
        venta = self.pedido(pagar_al_retirar=True)
        self.accion(venta, 'confirmar')
        datos = self.accion(venta, 'listo').json()
        self.assertNotIn('entregado', [a['id'] for a in datos['acciones']])
        self.assertEqual(datos['estado_texto'], 'Listo · cobrar al retirar')

        caja = Client()
        caja.force_login(self.cajero)
        lista = caja.get('/api/pos/pedidos-retiro').json()['pedidos']
        self.assertEqual((lista[0]['numero'], lista[0]['listo']), (venta.numero, True))
        pagos = {'pagos': [{'metodo_pago': 'efectivo', 'moneda': 'USD', 'monto': '30'},
                           {'metodo_pago': 'efectivo', 'moneda': 'USD', 'monto': '4', 'tipo': 'vuelto'}]}
        respuesta = caja.post(f'/api/pos/pedidos-retiro/{venta.id}/cobrar', json.dumps(pagos), content_type='application/json')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        venta.refresh_from_db()
        self.assertEqual((venta.estado, venta.turno_caja_id), ('entregado', self.turno.id))
        # Fondo $20 + 30 cobrados - 4 de vuelto
        self.assertEqual(montos_esperados(self.turno)[('efectivo', 'USD')], D('46'))
        self.assertEqual(caja.get('/api/pos/pedidos-retiro').json()['pedidos'], [])

    def test_otra_sede_no(self):
        sur = Sede.objects.create(nombre='Sur')
        ProductoSede.objects.create(producto=self.caja_torta, sede=sur)
        venta = self.pedido(sede=sur)
        self.assertEqual(self.api.get(f'/api/panel/pedidos/{venta.id}').status_code, 404)
        self.assertEqual(self.accion(venta, 'aprobar').status_code, 404)

    def test_cajero_no_entra_a_la_bandeja(self):
        self.api.force_login(self.cajero)
        self.assertEqual(self.api.get('/api/panel/pedidos').status_code, 403)

    def test_cajero_entrega_pedido_pagado_en_linea(self):
        venta = self.pedido()
        self.accion(venta, 'aprobar')
        datos = self.accion(venta, 'listo').json()
        self.assertEqual(datos['estado_texto'], 'Listo para retirar')
        self.assertIn('Marcar como retirado', [a['texto'] for a in datos['acciones']])

        caja = Client()
        caja.force_login(self.cajero)
        lista = caja.get('/api/pos/pedidos-retiro').json()['pedidos']
        self.assertEqual((lista[0]['pagado'], lista[0]['listo']), (True, True))
        # Ya pagado: no se cobra otra vez.
        cobro = caja.post(f'/api/pos/pedidos-retiro/{venta.id}/cobrar', json.dumps({'pagos': []}), content_type='application/json')
        self.assertEqual(cobro.status_code, 400)
        respuesta = caja.post(f'/api/pos/pedidos-retiro/{venta.id}/entregar')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        venta.refresh_from_db()
        self.assertEqual(venta.estado, 'entregado')
        self.assertIsNone(venta.turno_caja)  # no entra a la caja: ya estaba pagado
        self.assertIn('entregó', venta.nota_interna)
        self.api.force_login(self.encargado)
        self.assertEqual(self.api.get(f'/api/panel/pedidos/{venta.id}').json()['estado_texto'], 'Retirado')

    def test_delivery_no_se_entrega_en_caja(self):
        venta = self.pedido(tipo_entrega='delivery')
        self.accion(venta, 'aprobar')
        self.accion(venta, 'listo')
        caja = Client()
        caja.force_login(self.cajero)
        self.assertEqual(caja.get('/api/pos/pedidos-retiro').json()['pedidos'], [])
        self.assertEqual(caja.post(f'/api/pos/pedidos-retiro/{venta.id}/entregar').status_code, 400)
