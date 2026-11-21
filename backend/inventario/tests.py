from datetime import date

from django.db import IntegrityError, transaction

from catalogo.models import CategoriaProducto, Producto
from catalogo.tests import CatalogoTestCase
from tenants.models import Sede

from .models import Lote, MovimientoInventario


class InventarioTest(CatalogoTestCase):
    def setUp(self):
        super().setUp()
        self.sede = Sede.objects.create(nombre='Principal')
        categoria = CategoriaProducto.objects.create(nombre='Chocolatería')
        self.cacao = Producto.objects.create(
            categoria=categoria, nombre='Cacao', tipo_venta='fraccionado', unidad_medida='kg'
        )

    def lote(self, **campos):
        datos = {
            'sede': self.sede,
            'producto': self.cacao,
            'numero_lote': 'L1',
            'fecha_ingreso': date.today(),
            'cantidad_inicial': 50,
            'cantidad_actual': 50,
            'costo_unitario': 3,
        }
        datos.update(campos)
        return Lote.objects.create(**datos)

    def test_lote_sin_proveedor_ni_vencimiento(self):
        lote = self.lote()
        self.assertIsNone(lote.proveedor_id)
        self.assertIsNone(lote.fecha_vencimiento)

    def test_cantidad_actual_no_negativa(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.lote(cantidad_actual=-1)

    def test_lote_necesita_sede(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.lote(sede=None)

    def test_movimiento_con_un_solo_origen(self):
        lote = self.lote()
        with self.assertRaises(IntegrityError), transaction.atomic():
            MovimientoInventario.objects.create(
                lote=lote,
                tipo_movimiento='venta',
                cantidad=-1,
                venta_id='0192f3a1-7c4e-7b2a-8000-000000000001',
                merma_id='0192f3a1-7c4e-7b2a-8000-000000000002',
            )

    def test_tipo_de_movimiento_invalido(self):
        lote = self.lote()
        with self.assertRaises(IntegrityError), transaction.atomic():
            MovimientoInventario.objects.create(lote=lote, tipo_movimiento='regalo', cantidad=-1)
