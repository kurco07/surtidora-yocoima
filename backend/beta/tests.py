from django.test import TestCase

from catalogo.models import CategoriaProducto, Producto
from tenants.contexto import usar_tenant
from tenants.models import Sede, Tenant
from usuarios.models import Rol, Usuario

PAGINAS = [
    '/beta/',
    '/beta/empresa/',
    '/beta/categorias/',
    '/beta/marcas/',
    '/beta/productos/',
    '/beta/inventario/',
    '/beta/movimientos/',
    '/beta/proveedores/',
    '/beta/usuarios/',
    '/beta/clientes/',
    '/beta/caja/',
    '/beta/ventas/',
    '/beta/globales/',
]


class PaginasBetaTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = Tenant.objects.create(nombre='EmpresaA', slug='a')
        cls.b = Tenant.objects.create(nombre='EmpresaB', slug='b')
        for tenant in (cls.a, cls.b):
            with usar_tenant(tenant.id):
                Sede.objects.create(nombre='Norte')
                categoria = CategoriaProducto.objects.create(nombre='Empaques')
                Producto.objects.create(
                    categoria=categoria,
                    nombre=f'Caja {tenant.nombre}',
                    tipo_venta='unidad',
                    unidad_medida='unidad',
                )
        cls.repartidor = Usuario.objects.create_user(
            'r@a.com', 'Repartidor A', 'x', tenant=cls.a, rol=Rol.objects.get(nombre=Rol.REPARTIDOR)
        )

    def test_sin_sesion_pide_entrar(self):
        respuesta = self.client.get('/beta/productos/')
        self.assertRedirects(respuesta, '/beta/entrar/?next=/beta/productos/')

    def test_todas_las_paginas_cargan(self):
        self.client.force_login(self.repartidor)
        for pagina in PAGINAS:
            with self.subTest(pagina=pagina):
                self.assertEqual(self.client.get(pagina).status_code, 200)

    def test_solo_ve_productos_de_su_empresa(self):
        self.client.force_login(self.repartidor)
        respuesta = self.client.get('/beta/productos/')
        self.assertContains(respuesta, 'Caja EmpresaA')
        self.assertNotContains(respuesta, 'Caja EmpresaB')

    def test_login_de_personal_sin_acceso_al_admin(self):
        # El repartidor no es staff: no entra al admin, pero sí a las páginas beta.
        respuesta = self.client.post('/beta/entrar/', {'username': 'r@a.com', 'password': 'x'})
        self.assertRedirects(respuesta, '/beta/')
