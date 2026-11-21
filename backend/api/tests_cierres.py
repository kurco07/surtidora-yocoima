"""Historial de cierres de caja en el panel (HU12)."""

from decimal import Decimal as D

from django.test import Client

from caja.models import Caja, MetodoPago
from caja.servicios import abrir_turno, cerrar_turno
from tenants.models import Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.tests import VentaTestCase


class CierresPanelTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        # Norte: venta de $10 pagada justo en efectivo y cierre con $1 de menos.
        self.vender([(self.cacao, 1)], [self.efectivo('10.00')])
        cerrar_turno(self.turno, {(MetodoPago.EFECTIVO, 'USD'): D('29.00')}, 'Faltó $1')
        # Sur: un turno abierto sin ventas.
        self.sur = Sede.objects.create(nombre='Sur')
        cajero_sur = Usuario.objects.create_user(
            'cajero.sur@test.com', 'Cajero Sur', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.CAJERO)
        )
        self.turno_sur = abrir_turno(Caja.objects.create(sede=self.sur, nombre='Caja 1'), cajero_sur)

        self.dueno = self.crear('dueno@test.com', Rol.ADMINISTRADOR, todas=True)
        self.gerente = self.crear('gerente@test.com', Rol.GERENTE, sedes=[self.sede])
        self.api = Client()

    def crear(self, email, rol, todas=False, sedes=()):
        usuario = Usuario.objects.create_user(
            email, email, 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=rol), acceso_todas_sedes=todas
        )
        for sede in sedes:
            UsuarioSede.objects.create(usuario=usuario, sede=sede)
        return usuario

    def listar(self, usuario, consulta=''):
        self.api.force_login(usuario)
        return self.api.get(f'/api/panel/cierres?periodo=semana{consulta}')

    def test_dueno_ve_turnos_de_todas_las_sedes(self):
        datos = self.listar(self.dueno).json()
        self.assertEqual(datos['estadisticas'], {'abiertos': 1, 'cerrados': 1, 'con_diferencias': 1, 'vendido': '10.00'})
        norte = next(t for t in datos['turnos'] if t['sede'] == 'Norte')
        self.assertEqual((norte['ventas'], norte['total'], norte['cuadra']), (1, '10.00', False))
        self.assertEqual(norte['diferencias'], {'USD': '-1.00'})

    def test_gerente_solo_su_sede(self):
        datos = self.listar(self.gerente).json()
        self.assertEqual({t['sede'] for t in datos['turnos']}, {'Norte'})
        self.assertEqual(self.listar(self.gerente, f'&sede={self.sur.id}').status_code, 403)
        self.assertEqual(self.api.get(f'/api/panel/cierres/{self.turno_sur.id}').status_code, 404)

    def test_detalle_con_arqueo_y_ventas(self):
        self.api.force_login(self.dueno)
        datos = self.api.get(f'/api/panel/cierres/{self.turno.id}').json()
        linea = datos['lineas'][0]
        self.assertEqual((linea['esperado'], linea['contado'], linea['diferencia']), ('30.00', '29.00', '-1.00'))
        self.assertEqual(datos['turno']['observaciones'], 'Faltó $1')
        self.assertEqual(len(datos['detalle_ventas']), 1)
        self.assertEqual(datos['detalle_ventas'][0]['pagos'][0]['monto'], '10.00')

    def test_cajero_no_entra(self):
        self.assertEqual(self.listar(self.cajero).status_code, 403)
