import json
from decimal import Decimal

from django.test import Client

from catalogo.models import PrecioProducto, Producto, ProductoSede
from tenants.models import Sede
from usuarios.models import Rol, Usuario
from ventas.tests import VentaTestCase

D = Decimal


class ApiProductosTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.dueno = Usuario.objects.create_user(
            'dueno@test.com',
            'Dueña',
            'x',
            tenant=self.tenant,
            rol=Rol.objects.get(nombre=Rol.ADMINISTRADOR),
            acceso_todas_sedes=True,
        )
        self.sur = Sede.objects.create(nombre='Sur')
        self.categoria = self.cacao.categoria
        self.api = Client()
        self.api.force_login(self.dueno)

    def enviar(self, metodo, url, datos):
        return getattr(self.api, metodo)(url, json.dumps(datos), content_type='application/json')

    def datos_nuevo(self, **cambios):
        datos = {
            'nombre': 'Harina de trigo',
            'categoria': str(self.categoria.id),
            'fraccionado': True,
            'unidad_medida': 'kg',
            'stock_minimo': '5',
            'precio_detal': '1.40',
            'precio_mayorista': '1.15',
            'sedes': [str(self.sede.id)],
            'activo': True,
        }
        datos.update(cambios)
        return datos

    def test_solo_administradores(self):
        self.api.force_login(self.cajero)
        self.assertEqual(self.api.get('/api/panel/productos').status_code, 403)

    def test_listado_con_filtros_y_estadisticas(self):
        datos = self.api.get('/api/panel/productos').json()
        self.assertEqual(datos['estadisticas']['productos'], 2)
        nombres = {p['nombre']: p for p in datos['productos']}
        self.assertEqual(nombres['Cacao']['precio_detal'], '10.00')
        self.assertEqual(nombres['Cacao']['stock'], '8')
        self.assertEqual(nombres['Caja para torta']['unidad'], 'uds')
        filtrado = self.api.get('/api/panel/productos?q=caja').json()['productos']
        self.assertEqual([p['nombre'] for p in filtrado], ['Caja para torta'])

    def test_crear_producto_fraccionado_con_precios_y_sedes(self):
        respuesta = self.enviar('post', '/api/panel/productos', self.datos_nuevo())
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        harina = Producto.objects.get(nombre='Harina de trigo')
        self.assertEqual((harina.tipo_venta, harina.unidad_medida), ('fraccionado', 'kg'))
        self.assertEqual(respuesta.json()['precio_detal'], '1.40')
        sedes = {s['nombre']: s['disponible'] for s in respuesta.json()['sedes']}
        self.assertEqual(sedes, {'Norte': True, 'Sur': False})

    def test_cambiar_precio_guarda_historial(self):
        url = f'/api/panel/productos/{self.caja_torta.id}'
        detalle = self.api.get(url).json()
        detalle['precio_detal'] = '1.80'
        respuesta = self.enviar('put', url, detalle)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        precios = PrecioProducto.objects.filter(producto=self.caja_torta, tipo_cliente=self.detal)
        self.assertEqual(sorted(p.precio for p in precios), [D('1.50'), D('1.80')])
        # El mayorista no cambió: no se crea un precio nuevo.
        self.assertEqual(PrecioProducto.objects.filter(producto=self.caja_torta, tipo_cliente=self.mayor).count(), 1)
        self.assertEqual(respuesta.json()['precio_detal'], '1.80')

    def test_quitar_sede_la_desmarca_sin_borrar(self):
        url = f'/api/panel/productos/{self.caja_torta.id}'
        detalle = self.api.get(url).json()
        detalle['sedes'] = []
        self.enviar('put', url, detalle)
        asignacion = ProductoSede.objects.get(producto=self.caja_torta, sede=self.sede)
        self.assertFalse(asignacion.disponible)

    def test_errores_por_campo(self):
        respuesta = self.enviar(
            'post', '/api/panel/productos', self.datos_nuevo(nombre='', unidad_medida='unidad', precio_detal='abc')
        )
        self.assertEqual(respuesta.status_code, 400)
        campos = respuesta.json()['campos']
        self.assertIn('nombre', campos)
        self.assertIn('unidad_medida', campos)

    def test_nombre_repetido(self):
        respuesta = self.enviar('post', '/api/panel/productos', self.datos_nuevo(nombre='CACAO'))
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('Ya existe un producto', respuesta.json()['detalle'])

    def test_presentacion_necesita_contenido(self):
        datos = self.datos_nuevo(nombre='Cacao 100 g', fraccionado=False, producto_base=str(self.cacao.id))
        respuesta = self.enviar('post', '/api/panel/productos', datos)
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('contenido_neto', respuesta.json()['campos'])
        datos.update(contenido_neto='100', unidad_contenido='g')
        respuesta = self.enviar('post', '/api/panel/productos', datos)
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        bolsa = Producto.objects.get(nombre='Cacao 100 g')
        self.assertEqual((bolsa.tipo_venta, bolsa.producto_base), ('unidad', self.cacao))

    def test_eliminar(self):
        # Con lotes no se puede: hay que desactivarlo.
        respuesta = self.api.delete(f'/api/panel/productos/{self.cacao.id}')
        self.assertEqual(respuesta.status_code, 409)
        self.assertIn('Desactívalo', respuesta.json()['detalle'])
        # Uno recién creado, sin historial, sí.
        nuevo = self.enviar('post', '/api/panel/productos', self.datos_nuevo()).json()
        self.assertEqual(self.api.delete(f'/api/panel/productos/{nuevo["id"]}').status_code, 204)
        self.assertFalse(Producto.objects.filter(pk=nuevo['id']).exists())
