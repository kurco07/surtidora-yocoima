"""Reportes del panel (HU13): ventas, ganancia bruta real y desgloses."""

from decimal import Decimal as D

from django.test import Client

from caja.models import Caja
from caja.servicios import abrir_turno
from catalogo.models import ProductoSede
from tenants.models import Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.servicios import registrar_venta_mostrador
from ventas.tests import VentaTestCase


class ReportesTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        # Costos: cacao a $6/kg en el lote que vence antes, cajas a $1.
        self.lote_vence_antes.costo_unitario = D('6')
        self.lote_vence_antes.save()
        self.vender([(self.cacao, 2)], [self.efectivo('20.00')])  # $20, costo $12
        self.vender([(self.caja_torta, 2)], [self.efectivo('3.00')])  # $3, costo $2

        self.sur = Sede.objects.create(nombre='Sur')
        ProductoSede.objects.create(producto=self.caja_torta, sede=self.sur)
        self.lote(self.caja_torta, 10, dias=None, sede=self.sur)
        cajero_sur = Usuario.objects.create_user(
            'cajero.sur@test.com', 'Cajero Sur', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.CAJERO)
        )
        turno = abrir_turno(Caja.objects.create(sede=self.sur, nombre='Caja 1'), cajero_sur)
        registrar_venta_mostrador(
            turno=turno, usuario=cajero_sur, lineas=[(self.caja_torta, 4)], pagos=[self.efectivo('6.00')]
        )

        self.dueno = Usuario.objects.create_user(
            'dueno@test.com', 'Dueño', 'x', tenant=self.tenant,
            rol=Rol.objects.get(nombre=Rol.ADMINISTRADOR), acceso_todas_sedes=True,
        )
        self.gerente = Usuario.objects.create_user(
            'gerente@test.com', 'Gerente', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.GERENTE)
        )
        UsuarioSede.objects.create(usuario=self.gerente, sede=self.sede)
        self.api = Client()

    def pedir(self, usuario, consulta='periodo=semana'):
        self.api.force_login(usuario)
        return self.api.get(f'/api/panel/reportes?{consulta}')

    def test_resumen_con_ganancia_real(self):
        datos = self.pedir(self.dueno).json()
        self.assertEqual(datos['estadisticas']['ventas'], '29.00')
        self.assertEqual(datos['estadisticas']['pedidos'], 3)
        self.assertEqual(datos['estadisticas']['costo'], '18.00')  # 12 + 2 + 4
        self.assertEqual(datos['estadisticas']['ganancia'], '11.00')
        self.assertEqual(len(datos['barras']), 7)
        self.assertTrue(datos['barras'][-1]['actual'])
        self.assertEqual(datos['canales'][1]['porcentaje'], 100.0)
        self.assertEqual(datos['mas_vendidos'][0]['producto'], 'Cacao')
        self.assertEqual(datos['mas_vendidos'][0]['margen'], 40.0)
        self.assertEqual([s['sede'] for s in datos['por_sede']], ['Norte', 'Sur'])
        self.assertEqual(sum(h['pedidos'] for h in datos['horas']), 3)

    def test_gerente_solo_su_sede(self):
        datos = self.pedir(self.gerente).json()
        self.assertEqual(datos['estadisticas']['ventas'], '23.00')
        self.assertEqual([s['sede'] for s in datos['por_sede']], ['Norte'])
        self.assertEqual(self.pedir(self.gerente, f'periodo=mes&sede={self.sur.id}').status_code, 403)

    def test_rango_personalizado(self):
        datos = self.pedir(self.dueno, 'periodo=personalizado&desde=2020-01-01&hasta=2020-03-31').json()
        self.assertEqual(datos['estadisticas']['pedidos'], 0)
        self.assertEqual(len(datos['barras']), 13)  # 91 días -> 13 semanas
        self.assertEqual(self.pedir(self.dueno, 'periodo=personalizado&desde=2020-05-01&hasta=2020-01-01').status_code, 400)
        self.assertEqual(self.pedir(self.dueno, 'periodo=personalizado').status_code, 400)
