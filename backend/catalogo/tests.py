from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from tenants.contexto import usar_tenant
from tenants.models import Sede, Tenant

from .models import CategoriaProducto, Marca, PrecioProducto, Producto, ProductoSede, TipoCliente


class CatalogoTestCase(TestCase):
    """Todas las pruebas corren dentro de una empresa, como en la app real."""

    @classmethod
    def setUpTestData(cls):
        cls.tenant = Tenant.objects.create(nombre='Surtidora', slug='surtidora')

    def setUp(self):
        contexto = usar_tenant(self.tenant.id)
        contexto.__enter__()
        self.addCleanup(contexto.__exit__, None, None, None)

    def assertRechaza(self, funcion):
        """La base de datos o la validación del formulario lo rechaza."""
        with self.assertRaises((IntegrityError, ValidationError, ProtectedError)), transaction.atomic():
            funcion()

    def granel(self, nombre='AFRECHO', categoria=None):
        return Producto.objects.create(
            categoria=categoria or self.categoria,
            nombre=nombre,
            tipo_venta='fraccionado',
            unidad_medida='kg',
        )


class ProductoTest(CatalogoTestCase):
    def setUp(self):
        super().setUp()
        self.categoria = CategoriaProducto.objects.create(nombre='Granos')

    def test_nombre_se_normaliza(self):
        producto = self.granel(nombre='  AJONJOLI   BLANCO ')
        self.assertEqual(producto.nombre, 'AJONJOLI BLANCO')

    def test_tipo_de_venta_y_unidad_coherentes(self):
        self.assertRechaza(
            lambda: Producto.objects.create(
                categoria=self.categoria, nombre='Molde', tipo_venta='unidad', unidad_medida='kg'
            )
        )
        self.assertRechaza(
            lambda: Producto.objects.create(
                categoria=self.categoria, nombre='Harina', tipo_venta='fraccionado', unidad_medida='unidad'
            )
        )

    def test_nombre_repetido_sin_importar_mayusculas(self):
        self.granel()
        self.assertRechaza(lambda: self.granel(nombre='afrecho'))

    def test_decimales_exactos(self):
        producto = self.granel()
        precio = PrecioProducto.objects.create(
            producto=producto,
            tipo_cliente=TipoCliente.objects.get(nombre='Mayorista'),
            precio=Decimal('0.10'),
            moneda='USD',
            vigente_desde=timezone.now(),
        )
        precio.refresh_from_db()
        self.assertEqual(precio.precio + Decimal('0.20'), Decimal('0.30'))

    def test_moneda_invalida(self):
        producto = self.granel()
        self.assertRechaza(
            lambda: PrecioProducto.objects.create(
                producto=producto,
                tipo_cliente=TipoCliente.objects.first(),
                precio=1,
                moneda='EUR',
                vigente_desde=timezone.now(),
            )
        )


class SedesTest(CatalogoTestCase):
    def setUp(self):
        super().setUp()
        self.sede1 = Sede.objects.create(nombre='Sede 1')
        self.sede2 = Sede.objects.create(nombre='Sede 2')
        self.categoria = CategoriaProducto.objects.create(nombre='Granos')
        self.afrecho = self.granel()
        self.detal = TipoCliente.objects.get(nombre='Detal')

    def precio(self, monto, sede=None, hace_dias=0):
        return PrecioProducto.objects.create(
            producto=self.afrecho,
            tipo_cliente=self.detal,
            sede=sede,
            precio=Decimal(monto),
            moneda='USD',
            vigente_desde=timezone.now() - timedelta(days=hace_dias),
        )

    def test_cada_sede_maneja_sus_productos(self):
        cacao = self.granel(nombre='CACAO')
        ProductoSede.objects.create(producto=self.afrecho, sede=self.sede1)
        ProductoSede.objects.create(producto=cacao, sede=self.sede1)
        ProductoSede.objects.create(producto=cacao, sede=self.sede2)
        ProductoSede.objects.create(producto=self.afrecho, sede=self.sede2, disponible=False)
        self.assertEqual(set(Producto.objects.disponibles_en(self.sede1)), {self.afrecho, cacao})
        self.assertEqual(list(Producto.objects.disponibles_en(self.sede2)), [cacao])

    def test_producto_asignado_dos_veces_a_la_misma_sede(self):
        ProductoSede.objects.create(producto=self.afrecho, sede=self.sede1)
        self.assertRechaza(lambda: ProductoSede.objects.create(producto=self.afrecho, sede=self.sede1))

    def test_stock_minimo_por_sede(self):
        self.afrecho.stock_minimo = 10
        en_sede1 = ProductoSede.objects.create(producto=self.afrecho, sede=self.sede1)
        en_sede2 = ProductoSede.objects.create(producto=self.afrecho, sede=self.sede2, stock_minimo=3)
        self.assertEqual(en_sede1.stock_minimo_efectivo, 10)
        self.assertEqual(en_sede2.stock_minimo_efectivo, 3)

    def test_precio_general_vale_en_todas_las_sedes(self):
        self.precio('3.00', hace_dias=1)
        self.assertEqual(self.afrecho.precio_vigente(self.detal, self.sede1).precio, Decimal('3.00'))
        self.assertEqual(self.afrecho.precio_vigente(self.detal, self.sede2).precio, Decimal('3.00'))

    def test_precio_de_sede_reemplaza_al_general(self):
        self.precio('3.00', hace_dias=1)
        self.precio('3.50', sede=self.sede2, hace_dias=1)
        self.assertEqual(self.afrecho.precio_vigente(self.detal, self.sede1).precio, Decimal('3.00'))
        self.assertEqual(self.afrecho.precio_vigente(self.detal, self.sede2).precio, Decimal('3.50'))

    def test_se_usa_el_precio_mas_reciente_y_no_uno_futuro(self):
        self.precio('3.00', hace_dias=10)
        self.precio('3.20', hace_dias=2)
        self.precio('9.99', hace_dias=-5)  # programado para dentro de 5 días
        self.assertEqual(self.afrecho.precio_vigente(self.detal, self.sede1).precio, Decimal('3.20'))

    def test_precio_repetido_en_misma_sede_y_fecha(self):
        general = self.precio('3.00')
        self.assertRechaza(
            lambda: PrecioProducto.objects.create(
                producto=self.afrecho,
                tipo_cliente=self.detal,
                precio=4,
                moneda='USD',
                vigente_desde=general.vigente_desde,
            )
        )


class PresentacionTest(CatalogoTestCase):
    def setUp(self):
        super().setUp()
        self.categoria = CategoriaProducto.objects.create(nombre='Granos')
        self.afrecho = self.granel()

    def presentacion(self, **campos):
        datos = {
            'categoria': self.categoria,
            'nombre': 'AFRECHO 500 G',
            'tipo_venta': 'unidad',
            'unidad_medida': 'unidad',
            'producto_base': self.afrecho,
            'contenido_neto': 500,
            'unidad_contenido': 'g',
        }
        datos.update(campos)
        return Producto(**datos)

    def test_presentacion_valida(self):
        bolsa = self.presentacion()
        bolsa.full_clean()
        bolsa.save()
        self.assertEqual(list(self.afrecho.presentaciones.all()), [bolsa])

    def test_presentacion_se_vende_por_unidad(self):
        self.assertRechaza(
            lambda: self.presentacion(tipo_venta='fraccionado', unidad_medida='kg').save()
        )

    def test_presentacion_necesita_contenido(self):
        self.assertRechaza(
            lambda: self.presentacion(contenido_neto=None, unidad_contenido=None).save()
        )

    def test_contenido_sin_unidad(self):
        # Caso que encontramos antes: en un CHECK, NULL no cuenta como falso.
        self.assertRechaza(lambda: self.presentacion(unidad_contenido=None).save())

    def test_contenido_debe_ser_positivo(self):
        self.assertRechaza(lambda: self.presentacion(contenido_neto=0).save())

    def test_magnitud_distinta_a_la_base(self):
        with self.assertRaises(ValidationError) as error:
            self.presentacion(unidad_contenido='ml').full_clean()
        self.assertIn('unidad_contenido', error.exception.message_dict)

    def test_no_hay_presentacion_de_presentacion(self):
        bolsa = self.presentacion()
        bolsa.save()
        with self.assertRaises(ValidationError):
            self.presentacion(nombre='AFRECHO 100 G', producto_base=bolsa, contenido_neto=100).full_clean()

    def test_producto_no_es_su_propia_base(self):
        def propia_base():
            self.afrecho.producto_base = self.afrecho
            self.afrecho.save()

        self.assertRechaza(propia_base)

    def test_no_se_borra_base_con_presentaciones(self):
        self.presentacion().save()
        self.assertRechaza(self.afrecho.delete)


class CategoriaMarcaTest(CatalogoTestCase):
    def setUp(self):
        super().setUp()
        self.empaques = CategoriaProducto.objects.create(nombre='Empaques')
        self.reposteria = CategoriaProducto.objects.create(nombre='Repostería')
        self.cajas = CategoriaProducto.objects.create(nombre='Cajas', categoria_padre=self.empaques)

    def test_subcategorias_con_igual_nombre_en_distinto_padre(self):
        CategoriaProducto.objects.create(nombre='Accesorios', categoria_padre=self.empaques)
        CategoriaProducto.objects.create(nombre='Accesorios', categoria_padre=self.reposteria)

    def test_categoria_principal_repetida(self):
        self.assertRechaza(lambda: CategoriaProducto.objects.create(nombre='EMPAQUES'))

    def test_solo_dos_niveles(self):
        with self.assertRaises(ValidationError):
            CategoriaProducto(nombre='Cajas grandes', categoria_padre=self.cajas).full_clean()

    def test_filtrar_categoria_incluye_subcategorias(self):
        caja = Producto.objects.create(
            categoria=self.cajas, nombre='Caja 35x35', tipo_venta='unidad', unidad_medida='unidad'
        )
        bolsa = Producto.objects.create(
            categoria=self.empaques, nombre='Bolsa kraft', tipo_venta='unidad', unidad_medida='unidad'
        )
        self.assertEqual(set(Producto.objects.de_categoria(self.empaques)), {caja, bolsa})
        self.assertEqual(list(Producto.objects.de_categoria(self.cajas)), [caja])

    def test_no_se_borra_categoria_con_subcategorias(self):
        self.assertRechaza(self.empaques.delete)

    def test_marca_unica_y_normalizada(self):
        marca = Marca.objects.create(nombre='  Wepa ')
        self.assertEqual(marca.nombre, 'Wepa')
        self.assertRechaza(lambda: Marca.objects.create(nombre='WEPA'))
