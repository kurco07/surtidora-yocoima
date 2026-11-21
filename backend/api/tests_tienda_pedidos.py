"""Tienda online, parte 2 (HU15, HU16): carrito, direcciones y pedidos con
comprobante. El pedido queda pendiente y NO descuenta stock ni toca la caja."""

import json
import shutil
import tempfile
from decimal import Decimal as D

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings

from clientes.models import Cliente
from tenants.models import ConfiguracionTienda, Tenant
from ventas.models import Venta
from ventas.tests import VentaTestCase

PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 64


class PedidosTiendaTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.archivos = tempfile.mkdtemp()
        self.ajustes = override_settings(MEDIA_ROOT=self.archivos)
        self.ajustes.enable()
        ConfiguracionTienda.objects.create(
            costo_delivery=D('2'), pago_movil='0412-1234567 · Banesco · J-12345678-9', zelle='pagos@tienda.com'
        )
        self.slug = Tenant.objects.get(pk=self.tenant.pk).slug
        self.web = Client()
        self.web.get(f'/api/tienda/{self.slug}')
        self.web.post(
            f'/api/tienda/{self.slug}/registro',
            json.dumps({'nombre': 'Valeria', 'email': 'vale@correo.com', 'clave': 'Reposteria-2026'}),
            content_type='application/json',
        )

    def tearDown(self):
        self.ajustes.disable()
        shutil.rmtree(self.archivos, ignore_errors=True)
        super().tearDown()

    def url(self, ruta):
        return f'/api/tienda/{self.slug}/{ruta}'

    def agregar(self, producto, cantidad):
        cuerpo = {'producto': str(producto.id), 'cantidad': cantidad, 'sede': str(self.sede.id)}
        return self.web.post(self.url('carrito'), json.dumps(cuerpo), content_type='application/json')

    def direccion(self):
        respuesta = self.web.post(
            self.url('direcciones'), json.dumps({'alias': 'Casa', 'direccion': 'Av. Principal'}),
            content_type='application/json',
        )
        return respuesta.json()['id']

    def pedir(self, **datos):
        cuerpo = {'sede': str(self.sede.id), 'tipo_entrega': 'retiro_tienda', **datos}
        return self.web.post(self.url('pedidos'), cuerpo)  # multipart

    def test_carrito_necesita_cuenta(self):
        self.web.post(self.url('salir'))
        self.assertEqual(self.agregar(self.cacao, '1').status_code, 401)

    def test_carrito_suma_cambia_y_quita(self):
        self.agregar(self.cacao, '1')
        self.agregar(self.cacao, '0.5')
        datos = self.agregar(self.caja_torta, '2').json()
        self.assertEqual([l['cantidad'] for l in datos['lineas']], ['1.5', '2'])
        self.assertEqual(datos['subtotal'], '18.00')  # 1.5 kg x $10 + 2 x $1.50
        self.assertEqual({m['id'] for m in datos['metodos']}, {'pago_movil', 'zelle', 'efectivo'})
        self.assertIn('cantidad', self.agregar(self.caja_torta, '1.5').json()['campos'])
        url = self.url(f'carrito/{self.caja_torta.id}')
        datos = self.web.put(url, json.dumps({'cantidad': '5', 'sede': str(self.sede.id)}), content_type='application/json').json()
        self.assertEqual(datos['lineas'][1]['cantidad'], '5')
        datos = self.web.delete(f'{url}?sede={self.sede.id}').json()
        self.assertEqual(len(datos['lineas']), 1)

    def test_pedido_con_pago_movil_y_delivery(self):
        self.agregar(self.cacao, '1')
        self.agregar(self.caja_torta, '2')
        comprobante = SimpleUploadedFile('captura.png', PNG, content_type='image/png')
        respuesta = self.pedir(
            tipo_entrega='delivery', direccion=self.direccion(), metodo_pago='pago_movil',
            referencia='003842911', comprobante=comprobante,
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        datos = respuesta.json()
        self.assertEqual((datos['estado_texto'], datos['total'], datos['costo_envio']), ('Pago por verificar', '15.00', '2.00'))
        self.assertEqual((datos['pago']['moneda'], datos['pago']['monto']), ('VES', '540.00'))  # $15 x 36

        venta = Venta.objects.get(pk=datos['id'])
        self.assertEqual((venta.canal, venta.estado), ('ecommerce', 'pendiente'))
        self.assertIsNone(venta.turno_caja)  # no toca la caja
        self.assertTrue(all(d.lote_id is None for d in venta.detalles.all()))
        self.assertStock(self.lote_cajas, 50)  # el stock se descuenta al aprobar
        self.assertEqual(self.web.get(self.url('carrito') + f'?sede={self.sede.id}').json()['lineas'], [])
        archivo = self.web.get(self.url(f'pedidos/{venta.id}/comprobante'))
        self.assertEqual(b''.join(archivo.streaming_content), PNG)
        self.assertEqual(len(self.web.get(self.url('pedidos')).json()['pedidos']), 1)

    def test_comprobante_obligatorio_y_valido(self):
        self.agregar(self.caja_torta, '1')
        campos = self.pedir(metodo_pago='pago_movil').json()['campos']
        self.assertEqual(set(campos), {'comprobante', 'referencia'})
        falso = SimpleUploadedFile('virus.png', b'MZ no soy una imagen', content_type='image/png')
        campos = self.pedir(metodo_pago='zelle', comprobante=falso).json()['campos']
        self.assertIn('comprobante', campos)

    def test_efectivo_solo_al_retirar(self):
        self.agregar(self.caja_torta, '2')
        campos = self.pedir(tipo_entrega='delivery', direccion=self.direccion(), metodo_pago='efectivo').json()['campos']
        self.assertIn('metodo_pago', campos)
        respuesta = self.pedir(metodo_pago='efectivo')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()['estado_texto'], 'Pagas al retirar')
        venta = Venta.objects.get(pk=respuesta.json()['id'])
        self.assertTrue(venta.pagar_al_retirar)
        self.assertFalse(venta.pagos.exists())

    def test_sin_stock_no_se_puede_pedir(self):
        datos = self.agregar(self.caja_torta, '80').json()  # hay 50
        self.assertFalse(datos['puede_pedir'])
        self.assertEqual(datos['lineas'][0]['problema'], 'Solo quedan 50.')
        self.assertEqual(self.pedir(metodo_pago='efectivo').status_code, 400)

    def test_otro_cliente_no_ve_el_pedido(self):
        self.agregar(self.caja_torta, '1')
        venta_id = self.pedir(metodo_pago='efectivo').json()['id']
        otro = Cliente.objects.create(tipo_cliente=self.detal, nombre='Otro', email='otro@correo.com')
        otro.set_password('Reposteria-2026')
        otro.save()
        self.web.post(
            self.url('entrar'), json.dumps({'email': 'otro@correo.com', 'clave': 'Reposteria-2026'}),
            content_type='application/json',
        )
        self.assertEqual(self.web.get(self.url(f'pedidos/{venta_id}')).status_code, 404)
        self.assertEqual(self.web.get(self.url(f'pedidos/{venta_id}/comprobante')).status_code, 404)

    def test_pedido_pendiente_no_cuenta_como_venta(self):
        from usuarios.models import Rol, Usuario

        dueno = Usuario.objects.create_user(
            'dueno@test.com', 'Dueño', 'x', tenant=self.tenant,
            rol=Rol.objects.get(nombre=Rol.ADMINISTRADOR), acceso_todas_sedes=True,
        )
        self.agregar(self.caja_torta, '2')
        self.pedir(metodo_pago='efectivo')
        panel = Client()
        panel.force_login(dueno)
        inicio = panel.get('/api/panel/inicio?periodo=hoy').json()
        self.assertEqual(inicio['estadisticas']['ventas'], '0.00')
        self.assertEqual(len(inicio['recientes']), 1)  # pero sí aparece en recientes
        self.assertEqual(panel.get('/api/panel/reportes?periodo=semana').json()['estadisticas']['ventas'], '0.00')

    def test_cliente_ve_el_motivo_pero_no_quien(self):
        from usuarios.models import Rol, Usuario
        from ventas import pedidos

        self.agregar(self.caja_torta, '1')
        venta = Venta.objects.get(pk=self.pedir(metodo_pago='efectivo', observaciones='Bien sellado').json()['id'])
        encargada = Usuario.objects.create_user(
            'ana@test.com', 'Ana Torres', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.ENCARGADO_DESPACHO)
        )
        pedidos.rechazar(venta, encargada, 'No hay stock del color pedido')
        datos = self.web.get(self.url(f'pedidos/{venta.id}')).json()
        self.assertEqual(datos['estado_texto'], 'Cancelado')
        self.assertEqual(datos['motivo_cancelacion'], 'No hay stock del color pedido')
        self.assertEqual(datos['observaciones'], 'Bien sellado')
        self.assertNotIn('Ana Torres', json.dumps(datos))
