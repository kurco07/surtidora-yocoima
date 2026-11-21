"""Gerente de sede: solo ve sus sedes y no modifica el catálogo."""

import json

from django.test import Client

from caja.models import Caja
from caja.servicios import abrir_turno
from catalogo.models import ProductoSede
from tenants.models import Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.servicios import registrar_venta_mostrador
from ventas.tests import VentaTestCase



class PermisosPanelTest(VentaTestCase):
    """Norte (de VentaTestCase) tiene ventas y stock; Sur tiene los suyos."""

    def setUp(self):
        super().setUp()
        self.sur = Sede.objects.create(nombre='Sur')
        ProductoSede.objects.create(producto=self.caja_torta, sede=self.sur, stock_minimo=500)
        self.lote(self.caja_torta, 30, dias=None, sede=self.sur)
        cajero_sur = Usuario.objects.create_user(
            'cajero.sur@test.com', 'Cajero Sur', 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=Rol.CAJERO)
        )
        turno_sur = abrir_turno(Caja.objects.create(sede=self.sur, nombre='Caja 1'), cajero_sur)
        registrar_venta_mostrador(
            turno=turno_sur, usuario=cajero_sur, lineas=[(self.caja_torta, 4)], pagos=[self.efectivo('6.00')]
        )
        registrar_venta_mostrador(
            turno=self.turno, usuario=self.cajero, lineas=[(self.caja_torta, 2)], pagos=[self.efectivo('3.00')]
        )

        self.dueno = self.crear('dueno@test.com', Rol.ADMINISTRADOR, todas=True)
        self.gerente_norte = self.crear('gerente@test.com', Rol.GERENTE, sedes=[self.sede])
        self.admin_norte = self.crear('admin.norte@test.com', Rol.ADMINISTRADOR, sedes=[self.sede])
        self.api = Client()

    def crear(self, email, rol, todas=False, sedes=()):
        usuario = Usuario.objects.create_user(
            email, email, 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=rol), acceso_todas_sedes=todas
        )
        for sede in sedes:
            UsuarioSede.objects.create(usuario=usuario, sede=sede)
        return usuario

    def inicio(self, usuario, sede=None):
        self.api.force_login(usuario)
        url = '/api/panel/inicio?periodo=hoy' + (f'&sede={sede.id}' if sede else '')
        return self.api.get(url)

    def test_dueno_ve_todas_las_sedes_y_puede_filtrar(self):
        todas = self.inicio(self.dueno).json()
        self.assertEqual(todas['estadisticas']['ventas'], '9.00')
        self.assertEqual({s['nombre'] for s in todas['sedes']}, {'Norte', 'Sur'})
        solo_sur = self.inicio(self.dueno, self.sur).json()
        self.assertEqual(solo_sur['estadisticas']['ventas'], '6.00')
        self.assertEqual(solo_sur['sede'], str(self.sur.id))
        self.assertEqual({p['sede'] for p in solo_sur['recientes']}, {'Sur'})

    def test_gerente_solo_ve_su_sede(self):
        datos = self.inicio(self.gerente_norte).json()
        self.assertEqual(datos['estadisticas']['ventas'], '3.00')
        self.assertEqual([s['nombre'] for s in datos['sedes']], ['Norte'])
        self.assertEqual({p['sede'] for p in datos['recientes']}, {'Norte'})
        # El bajo stock de Sur (mínimo 500) no le aparece.
        self.assertNotIn('Sur', {a['sede'] for a in datos['bajo_stock']})
        self.assertFalse(datos['usuario']['puede_editar_catalogo'])

    def test_gerente_no_puede_pedir_otra_sede(self):
        self.assertEqual(self.inicio(self.gerente_norte, self.sur).status_code, 403)

    def test_admin_de_una_sede_tampoco_ve_las_demas(self):
        datos = self.inicio(self.admin_norte).json()
        self.assertEqual([s['nombre'] for s in datos['sedes']], ['Norte'])
        self.assertEqual(datos['estadisticas']['ventas'], '3.00')

    def test_gerente_ve_catalogo_con_stock_de_su_sede_pero_no_lo_edita(self):
        self.api.force_login(self.gerente_norte)
        lista = self.api.get('/api/panel/productos').json()
        self.assertFalse(lista['puede_editar'])
        cajas = next(p for p in lista['productos'] if p['nombre'] == 'Caja para torta')
        self.assertEqual(cajas['stock'], '48')  # Norte: 50 − 2; los 26 de Sur no cuentan.
        url = f'/api/panel/productos/{self.caja_torta.id}'
        self.assertEqual([s['nombre'] for s in self.api.get(url).json()['sedes']], ['Norte'])
        datos = {'nombre': 'Nuevo', 'categoria': str(self.cacao.categoria_id)}
        self.assertEqual(
            self.api.post('/api/panel/productos', json.dumps(datos), content_type='application/json').status_code,
            403,
        )
        self.assertEqual(self.api.put(url, json.dumps(datos), content_type='application/json').status_code, 403)
        self.assertEqual(self.api.delete(url).status_code, 403)

    def test_admin_de_una_sede_no_desmarca_las_sedes_que_no_ve(self):
        self.api.force_login(self.admin_norte)
        url = f'/api/panel/productos/{self.caja_torta.id}'
        detalle = self.api.get(url).json()
        detalle['sedes'] = []  # desmarca Norte, la única que ve
        respuesta = self.api.put(url, json.dumps(detalle), content_type='application/json')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertFalse(ProductoSede.objects.get(producto=self.caja_torta, sede=self.sede).disponible)
        self.assertTrue(ProductoSede.objects.get(producto=self.caja_torta, sede=self.sur).disponible)

    def test_gerente_puede_vender_en_el_pos(self):
        self.api.force_login(self.gerente_norte)
        self.assertEqual(self.api.get('/api/pos/estado').status_code, 200)

    def test_almacenista_no_entra_al_panel(self):
        almacenista = self.crear('alm@test.com', Rol.ALMACENISTA, sedes=[self.sede])
        self.assertEqual(self.inicio(almacenista).status_code, 403)
