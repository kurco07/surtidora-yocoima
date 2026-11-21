"""Tienda online (HU14): cuentas de cliente y catálogo público por sede."""

import json

from django.test import Client

from catalogo.models import TipoCliente
from clientes.models import Cliente
from tenants.contexto import usar_tenant
from tenants.models import Tenant
from ventas.tests import VentaTestCase


class TiendaTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.slug = Tenant.objects.get(pk=self.tenant.pk).slug
        self.web = Client(enforce_csrf_checks=True)
        # La primera visita deja la cookie CSRF.
        self.web.get(f'/api/tienda/{self.slug}')

    def post(self, ruta, datos):
        return self.web.post(
            f'/api/tienda/{self.slug}/{ruta}',
            json.dumps(datos),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=self.web.cookies['csrftoken'].value,
        )

    def registrar(self, **extra):
        return self.post(
            'registro', {'nombre': 'Valeria  Núñez', 'email': 'Vale@Correo.com', 'clave': 'Reposteria-2026', **extra}
        )

    def catalogo(self):
        return self.web.get(f'/api/tienda/{self.slug}/catalogo?sede={self.sede.id}').json()

    def test_registro_entra_y_ve_precio_detal(self):
        respuesta = self.registrar()
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        self.assertEqual(respuesta.json()['tipo'], TipoCliente.DETAL)
        self.assertEqual(self.web.get(f'/api/tienda/{self.slug}').json()['cliente']['nombre'], 'Valeria Núñez')
        cacao = next(p for p in self.catalogo()['productos'] if p['nombre'] == 'Cacao')
        self.assertEqual(cacao['precio'], '10.00')
        self.assertNotIn('precio_mayorista', cacao)

    def test_mayorista_ve_su_precio(self):
        self.registrar()
        Cliente.objects.filter(email='vale@correo.com').update(tipo_cliente=self.mayor)
        datos = self.catalogo()
        self.assertEqual(datos['tipo_precio'], TipoCliente.MAYORISTA)
        self.assertEqual(next(p for p in datos['productos'] if p['nombre'] == 'Cacao')['precio'], '8.00')

    def test_validaciones_y_no_reclama_clientes_de_caja(self):
        Cliente.objects.create(tipo_cliente=self.mayor, nombre='Dulcería', email='dulceria@correo.com')
        campos = self.registrar(email='dulceria@correo.com', clave='123', nombre='').json()['campos']
        self.assertEqual(set(campos), {'nombre', 'email', 'clave'})

    def test_entrar_y_salir(self):
        self.registrar()
        self.post('salir', {})
        self.assertIsNone(self.web.get(f'/api/tienda/{self.slug}').json()['cliente'])
        self.assertEqual(self.post('entrar', {'email': 'vale@correo.com', 'clave': 'mala'}).status_code, 401)
        respuesta = self.post('entrar', {'email': 'VALE@correo.com', 'clave': 'Reposteria-2026'})
        self.assertEqual(respuesta.status_code, 200)

    def test_csrf_obligatorio(self):
        respuesta = self.web.post(f'/api/tienda/{self.slug}/entrar', {}, content_type='application/json')
        self.assertEqual(respuesta.status_code, 403)

    def test_cliente_no_es_usuario_del_personal(self):
        self.registrar()
        self.assertEqual(self.web.get('/api/auth/yo').status_code, 403)
        self.assertEqual(self.web.get('/api/panel/inicio').status_code, 403)

    def test_otra_empresa_no_ve_nada(self):
        with usar_tenant(None, plataforma=True):
            otra = Tenant.objects.create(nombre='Otra', slug='otra-tienda')
        datos = self.web.get('/api/tienda/otra-tienda').json()
        self.assertEqual(datos['sedes'], [])
        respuesta = self.web.get(f'/api/tienda/otra-tienda/catalogo?sede={self.sede.id}')
        self.assertEqual(respuesta.status_code, 400)  # la sede de Yocoima no existe para "Otra"
        with usar_tenant(otra.id):
            self.assertFalse(Cliente.objects.exists())
        self.assertEqual(self.web.get('/api/tienda/no-existe').status_code, 404)
