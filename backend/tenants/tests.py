from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.test import TestCase

from catalogo.models import CategoriaProducto, Producto
from usuarios.models import Rol, Usuario, UsuarioSede

from .contexto import usar_tenant
from .models import ModeloTenant, Sede, Tenant


def crear_empresa(nombre):
    tenant = Tenant.objects.create(nombre=nombre, slug=nombre.lower())
    with usar_tenant(tenant.id):
        sede = Sede.objects.create(nombre='Principal')
        categoria = CategoriaProducto.objects.create(nombre='Empaques')
        producto = Producto.objects.create(
            categoria=categoria, nombre=f'Caja {nombre}', tipo_venta='unidad', unidad_medida='unidad'
        )
    return tenant, sede, categoria, producto


class AislamientoTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a, cls.sede_a, cls.cat_a, cls.prod_a = crear_empresa('EmpresaA')
        cls.b, cls.sede_b, cls.cat_b, cls.prod_b = crear_empresa('EmpresaB')

    def contar_con_sql(self, tabla):
        """Cuenta filas con SQL directo, sin pasar por los managers de Django:
        lo que se ve aquí depende solo del RLS de PostgreSQL."""
        with connection.cursor() as cursor:
            cursor.execute(f'SELECT count(*) FROM {tabla}')
            return cursor.fetchone()[0]

    def test_django_filtra_por_empresa_activa(self):
        with usar_tenant(self.a.id):
            self.assertEqual(list(Producto.objects.all()), [self.prod_a])
            self.assertFalse(Producto.objects.filter(pk=self.prod_b.pk).exists())

    def test_anonimo_no_ve_datos_con_tenant(self):
        with usar_tenant(None):
            self.assertEqual(Producto.objects.count(), 0)
            self.assertEqual(self.contar_con_sql('producto'), 0)

    def test_plataforma_ve_todo(self):
        with usar_tenant(None, plataforma=True):
            self.assertEqual(Producto.objects.count(), 2)

    def test_rls_filtra_aunque_el_codigo_no_filtre(self):
        with usar_tenant(self.a.id):
            self.assertEqual(self.contar_con_sql('producto'), 1)
            self.assertEqual(self.contar_con_sql('categoria_producto'), 1)
            self.assertEqual(self.contar_con_sql('tenant'), 1)
            # _base_manager no filtra en Django: la única barrera es el RLS.
            self.assertFalse(Producto._base_manager.filter(pk=self.prod_b.pk).exists())

    def test_rls_impide_escribir_en_otra_empresa(self):
        with usar_tenant(self.a.id), self.assertRaises(DatabaseError), transaction.atomic():
            CategoriaProducto.objects.create(tenant=self.b, nombre='Intrusa')

    def test_rls_impide_modificar_filas_de_otra_empresa(self):
        with usar_tenant(self.a.id), connection.cursor() as cursor:
            cursor.execute("UPDATE producto SET nombre = 'hackeado' WHERE id = %s", [self.prod_b.pk])
            self.assertEqual(cursor.rowcount, 0)

    def test_fk_compuesta_impide_mezclar_empresas(self):
        with usar_tenant(None, plataforma=True):
            with self.assertRaises(IntegrityError), transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
                Producto.objects.create(
                    tenant=self.a,
                    categoria=self.cat_b,
                    nombre='Mezclado',
                    tipo_venta='unidad',
                    unidad_medida='unidad',
                )

    def test_formulario_avisa_si_la_relacion_es_de_otra_empresa(self):
        producto = Producto(
            tenant=self.a, categoria=self.cat_b, nombre='X', tipo_venta='unidad', unidad_medida='unidad'
        )
        with self.assertRaises(ValidationError) as error:
            producto.full_clean()
        self.assertIn('categoria', error.exception.message_dict)

    def test_nombres_unicos_por_empresa(self):
        # 'Empaques' existe en A y en B (creadas en setUpTestData): permitido.
        with usar_tenant(self.a.id):
            repetida = CategoriaProducto(nombre='EMPAQUES')
            with self.assertRaises(ValidationError):
                repetida.full_clean()

    def test_empresa_se_asigna_sola(self):
        with usar_tenant(self.a.id):
            sede = Sede.objects.create(nombre='Sucursal Norte')
        self.assertEqual(sede.tenant_id, self.a.id)

    def test_todas_las_tablas_con_tenant_tienen_rls(self):
        tablas = [
            m._meta.db_table
            for m in apps.get_models()
            if issubclass(m, ModeloTenant) and not m._meta.proxy
        ]
        with connection.cursor() as cursor:
            cursor.execute(
                'SELECT relname FROM pg_class WHERE relname = ANY(%s)'
                ' AND relrowsecurity AND relforcerowsecurity',
                [tablas],
            )
            con_rls = {fila[0] for fila in cursor.fetchall()}
        faltan = sorted(set(tablas) - con_rls)
        self.assertEqual(faltan, [], f'Tablas con tenant sin RLS (agrégalas en una migración): {faltan}')


class UsuariosTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a, cls.sede_a, *_ = crear_empresa('EmpresaA')
        cls.b, cls.sede_b, *_ = crear_empresa('EmpresaB')
        cls.admin_rol = Rol.objects.get(nombre=Rol.ADMINISTRADOR)
        cls.plataforma = Usuario.objects.create_superuser('plataforma@test.com', 'Plataforma', 'x')
        cls.usuario_a = Usuario.objects.create_user(
            'a@test.com', 'Usuario A', 'x', tenant=cls.a, rol=cls.admin_rol
        )
        cls.usuario_b = Usuario.objects.create_user(
            'b@test.com', 'Usuario B', 'x', tenant=cls.b, rol=cls.admin_rol
        )

    def test_superusuario_de_plataforma_sin_empresa_ni_rol(self):
        self.assertIsNone(self.plataforma.tenant_id)
        self.assertIsNone(self.plataforma.rol_id)
        self.assertTrue(self.plataforma.es_plataforma)

    def test_personal_de_empresa_necesita_rol(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Usuario.objects.create_user('sinrol@test.com', 'Sin rol', 'x', tenant=self.a)

    def test_usuario_sin_empresa_debe_ser_superusuario(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Usuario.objects.create_user('suelto@test.com', 'Suelto', 'x')

    def test_cada_empresa_ve_solo_su_personal(self):
        with usar_tenant(self.a.id):
            self.assertEqual(list(Usuario.objects.all()), [self.usuario_a])

    def test_empleado_en_varias_sedes(self):
        with usar_tenant(self.a.id):
            norte = Sede.objects.create(nombre='Norte')
            tercera = Sede.objects.create(nombre='Tercera')
            UsuarioSede.objects.create(usuario=self.usuario_a, sede=self.sede_a)
            UsuarioSede.objects.create(usuario=self.usuario_a, sede=norte)
            self.assertEqual(set(self.usuario_a.sedes_permitidas()), {self.sede_a, norte})
            self.assertNotIn(tercera, self.usuario_a.sedes_permitidas())

    def test_acceso_a_todas_las_sedes(self):
        with usar_tenant(self.a.id):
            self.usuario_a.acceso_todas_sedes = True
            nueva = Sede.objects.create(nombre='Abierta después')
            self.assertEqual(set(self.usuario_a.sedes_permitidas()), {self.sede_a, nueva})

    def test_misma_sede_dos_veces(self):
        with usar_tenant(self.a.id):
            UsuarioSede.objects.create(usuario=self.usuario_a, sede=self.sede_a)
            with self.assertRaises(IntegrityError), transaction.atomic():
                UsuarioSede.objects.create(usuario=self.usuario_a, sede=self.sede_a)

    def test_sede_de_otra_empresa_rechazada(self):
        asignacion = UsuarioSede(tenant=self.a, usuario=self.usuario_a, sede=self.sede_b)
        with self.assertRaises(ValidationError) as error:
            asignacion.full_clean()
        self.assertIn('sede', error.exception.message_dict)
        with usar_tenant(None, plataforma=True):
            with self.assertRaises(IntegrityError), transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
                asignacion.save()


class PanelAdminTest(TestCase):
    """Recorre el panel como lo haría una persona, de punta a punta
    (login, middleware, filtros de Django y RLS)."""

    @classmethod
    def setUpTestData(cls):
        cls.a, cls.sede_a, cls.cat_a, cls.prod_a = crear_empresa('EmpresaA')
        cls.b, cls.sede_b, cls.cat_b, cls.prod_b = crear_empresa('EmpresaB')
        cls.dueno_a = Usuario.objects.create_user(
            'dueno@a.com',
            'Dueño A',
            'x',
            tenant=cls.a,
            rol=Rol.objects.get(nombre=Rol.ADMINISTRADOR),
            is_staff=True,
            is_superuser=True,
        )
        cls.plataforma = Usuario.objects.create_superuser('plataforma@test.com', 'Plataforma', 'x')

    def test_dueno_ve_solo_sus_productos(self):
        self.client.force_login(self.dueno_a)
        respuesta = self.client.get('/admin/catalogo/producto/')
        self.assertContains(respuesta, 'Caja EmpresaA')
        self.assertNotContains(respuesta, 'Caja EmpresaB')

    def test_dueno_no_puede_abrir_producto_de_otra_empresa(self):
        self.client.force_login(self.dueno_a)
        respuesta = self.client.get(f'/admin/catalogo/producto/{self.prod_b.pk}/change/')
        self.assertEqual(respuesta.status_code, 302)  # redirige: "no existe"

    def test_dueno_crea_categoria_y_se_asigna_su_empresa(self):
        self.client.force_login(self.dueno_a)
        respuesta = self.client.post(
            '/admin/catalogo/categoriaproducto/add/',
            {
                'nombre': '  Chocolatería  ',
                'categoria_padre': '',
                'descripcion': '',
                'subcategorias-TOTAL_FORMS': '1',
                'subcategorias-INITIAL_FORMS': '0',
                'subcategorias-0-nombre': 'Coberturas',
                'subcategorias-0-descripcion': '',
            },
        )
        self.assertEqual(respuesta.status_code, 302, getattr(respuesta, 'context', None))
        with usar_tenant(self.a.id):
            categoria = CategoriaProducto.objects.get(nombre='Chocolatería')
            subcategoria = categoria.subcategorias.get()
        self.assertEqual(categoria.tenant_id, self.a.id)
        self.assertEqual(subcategoria.tenant_id, self.a.id)
        self.assertEqual(subcategoria.nombre, 'Coberturas')

    def test_dueno_recibe_error_claro_si_repite_nombre(self):
        self.client.force_login(self.dueno_a)
        respuesta = self.client.post(
            '/admin/catalogo/categoriaproducto/add/',
            {
                'nombre': 'empaques',
                'categoria_padre': '',
                'descripcion': '',
                'subcategorias-TOTAL_FORMS': '0',
                'subcategorias-INITIAL_FORMS': '0',
            },
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya existe una categoría con ese nombre en ese nivel.')

    def test_dueno_crea_empleado_con_dos_sedes(self):
        with usar_tenant(self.a.id):
            norte = Sede.objects.create(nombre='Norte')
        self.client.force_login(self.dueno_a)
        respuesta = self.client.post(
            '/admin/usuarios/usuario/add/',
            {
                'email': 'cajero@a.com',
                'nombre': 'Cajero',
                'rol': Rol.objects.get(nombre=Rol.CAJERO).pk,
                'usable_password': 'true',
                'password1': 'clave-segura-123',
                'password2': 'clave-segura-123',
                'asignaciones_sede-TOTAL_FORMS': '2',
                'asignaciones_sede-INITIAL_FORMS': '0',
                'asignaciones_sede-0-sede': self.sede_a.pk,
                'asignaciones_sede-1-sede': norte.pk,
            },
        )
        self.assertEqual(respuesta.status_code, 302, getattr(respuesta, 'context', None))
        with usar_tenant(self.a.id):
            cajero = Usuario.objects.get(email='cajero@a.com')
            self.assertEqual(cajero.tenant_id, self.a.id)
            self.assertEqual(set(cajero.sedes_permitidas()), {self.sede_a, norte})

    def test_dueno_no_ve_empresas_ni_suscripciones(self):
        self.client.force_login(self.dueno_a)
        self.assertEqual(self.client.get('/admin/tenants/tenant/').status_code, 403)
        self.assertEqual(self.client.get('/admin/tenants/suscripcion/').status_code, 403)

    def test_plataforma_ve_todas_las_empresas(self):
        self.client.force_login(self.plataforma)
        respuesta = self.client.get('/admin/catalogo/producto/')
        self.assertContains(respuesta, 'Caja EmpresaA')
        self.assertContains(respuesta, 'Caja EmpresaB')
