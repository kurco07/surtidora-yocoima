from datetime import timedelta
from decimal import Decimal

from django.test import Client
from django.utils import timezone

from caja.models import Caja, TasaCambio
from catalogo.models import Producto
from clientes.models import Cliente
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.models import Venta
from ventas.tests import VentaTestCase

D = Decimal


class ApiPosTest(VentaTestCase):
    """Recorre la API como lo hace el frontend, con verificación CSRF activa."""

    def setUp(self):
        super().setUp()
        # El cajero de VentaTestCase ya tiene un turno abierto; este otro no.
        self.cajero_nuevo = Usuario.objects.create_user(
            'nuevo@test.com', 'Nuevo', 'clave-123', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.CAJERO)
        )
        UsuarioSede.objects.create(usuario=self.cajero_nuevo, sede=self.sede)
        self.caja_2 = Caja.objects.create(sede=self.sede, nombre='Caja 2')
        self.api = Client(enforce_csrf_checks=True)

    def entrar(self, email='nuevo@test.com', clave='clave-123'):
        self.api.get('/api/auth/csrf')
        return self.post('/api/auth/entrar', {'email': email, 'clave': clave})

    def post(self, url, datos):
        return self.api.post(
            url, datos, content_type='application/json', HTTP_X_CSRFTOKEN=self.api.cookies['csrftoken'].value
        )

    def test_sin_sesion_no_hay_acceso(self):
        self.assertEqual(self.api.get('/api/pos/estado').status_code, 403)

    def test_login_incorrecto(self):
        self.assertEqual(self.entrar(clave='mala').status_code, 401)

    def test_post_sin_token_csrf_es_rechazado(self):
        self.api.get('/api/auth/csrf')
        respuesta = self.api.post(
            '/api/auth/entrar', {'email': 'nuevo@test.com', 'clave': 'clave-123'}, content_type='application/json'
        )
        self.assertEqual(respuesta.status_code, 403)

    def test_flujo_completo_login_abrir_caja_catalogo_y_venta(self):
        respuesta = self.entrar()
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()['rol'], 'Cajero')
        self.assertTrue(respuesta.json()['puede_usar_pos'])

        estado = self.api.get('/api/pos/estado').json()
        self.assertIsNone(estado['turno'])
        cajas = {c['nombre']: c for c in estado['sedes'][0]['cajas']}
        self.assertEqual(cajas['Caja 1']['ocupada_por'], 'Cajero')
        self.assertIsNone(cajas['Caja 2']['ocupada_por'])

        # Sin turno no hay catálogo.
        self.assertEqual(self.api.get('/api/pos/catalogo').status_code, 409)

        respuesta = self.post('/api/pos/turno', {'caja': cajas['Caja 2']['id'], 'fondo_usd': '10'})
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(respuesta.json()['turno']['caja'], 'Caja 2')

        catalogo = self.api.get('/api/pos/catalogo').json()
        productos = {p['nombre']: p for p in catalogo['productos']}
        self.assertEqual(productos['Caja para torta']['precio_detal'], '1.50')
        self.assertEqual(productos['Caja para torta']['precio_mayorista'], '1.20')
        self.assertEqual(productos['Cacao']['stock'], '8')
        self.assertEqual(catalogo['tasa']['tasa'], '36')

        respuesta = self.post(
            '/api/pos/ventas',
            {
                'lineas': [{'producto': productos['Caja para torta']['id'], 'cantidad': 2}],
                'pagos': [
                    {'metodo_pago': 'efectivo', 'moneda': 'USD', 'monto': '5.00'},
                    {'tipo': 'vuelto', 'metodo_pago': 'efectivo', 'moneda': 'USD', 'monto': '2.00'},
                ],
            },
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()['total'], '3.00')
        self.assertEqual(respuesta.json()['vueltos'][0]['monto'], '2.00')
        self.assertEqual(Venta.objects.get(pk=respuesta.json()['id']).usuario, self.cajero_nuevo)

    def test_errores_de_negocio_llegan_como_mensaje(self):
        self.entrar()
        caja_id = str(self.caja_2.id)
        self.post('/api/pos/turno', {'caja': caja_id})
        respuesta = self.post(
            '/api/pos/ventas',
            {
                'lineas': [{'producto': str(self.caja_torta.id), 'cantidad': 2}],
                'pagos': [{'metodo_pago': 'efectivo', 'moneda': 'USD', 'monto': '1.00'}],
            },
        )
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('Faltan', respuesta.json()['detalle'])

    def test_cliente_mayorista_paga_precio_mayorista(self):
        mayorista = Cliente.objects.create(nombre='Dulces Ana', tipo_cliente=self.mayor)
        self.entrar()
        self.post('/api/pos/turno', {'caja': str(self.caja_2.id)})
        encontrados = self.api.get('/api/pos/clientes?q=dulces').json()
        self.assertEqual(encontrados[0]['tipo'], 'Mayorista')
        respuesta = self.post(
            '/api/pos/ventas',
            {
                'cliente': encontrados[0]['id'],
                'lineas': [{'producto': str(self.caja_torta.id), 'cantidad': 10}],
                'pagos': [{'metodo_pago': 'zelle', 'moneda': 'USD', 'monto': '12.00', 'referencia': 'Z1'}],
            },
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()['tipo_cliente'], 'Mayorista')

    def test_caja_ocupada(self):
        self.entrar()
        respuesta = self.post('/api/pos/turno', {'caja': str(self.caja.id)})
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('turno abierto', respuesta.json()['detalle'])

    def test_rol_sin_acceso_al_pos(self):
        almacenista = Usuario.objects.create_user(
            'alm@test.com', 'Alm', 'clave-123', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.ALMACENISTA)
        )
        self.entrar(almacenista.email)
        self.assertEqual(self.api.get('/api/pos/estado').status_code, 403)
