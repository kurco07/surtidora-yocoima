"""Personal en el panel: solo el administrador gestiona empleados (HU4)."""

import json

from django.test import Client

from tenants.models import Sede
from usuarios.models import Rol, Usuario, UsuarioSede
from ventas.tests import VentaTestCase


class PersonalPanelTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        self.sur = Sede.objects.create(nombre='Sur')
        self.dueno = self.crear('dueno@test.com', Rol.ADMINISTRADOR, todas=True)
        self.admin_norte = self.crear('admin.norte@test.com', Rol.ADMINISTRADOR, sedes=[self.sede])
        self.gerente = self.crear('gerente@test.com', Rol.GERENTE, sedes=[self.sede])
        self.cajero_sur = self.crear('cajero.sur@test.com', Rol.CAJERO, sedes=[self.sur])
        self.api = Client()

    def crear(self, email, rol, todas=False, sedes=()):
        usuario = Usuario.objects.create_user(
            email, email, 'x', tenant=self.tenant, rol=Rol.objects.get(nombre=rol), acceso_todas_sedes=todas
        )
        for sede in sedes:
            UsuarioSede.objects.create(usuario=usuario, sede=sede)
        return usuario

    def enviar(self, usuario, metodo, ruta, datos=None):
        self.api.force_login(usuario)
        if metodo == 'get':
            return self.api.get(f'/api/panel/personal{ruta}')
        return getattr(self.api, metodo)(
            f'/api/panel/personal{ruta}', json.dumps(datos or {}), content_type='application/json'
        )

    def nuevo(self, **extra):
        return {
            'nombre': 'Marisol  Peña',
            'email': 'Marisol@Test.com',
            'rol': Rol.CAJERO,
            'turno': 'manana',
            'telefono': '0412-555-0456',
            'fecha_ingreso': '2025-02-03',
            'sedes': [str(self.sede.id)],
            'activo': True,
            **extra,
        }

    def test_gerente_no_gestiona_personal(self):
        self.api.force_login(self.gerente)
        self.assertEqual(self.api.get('/api/panel/personal').status_code, 403)
        self.assertEqual(self.enviar(self.gerente, 'post', '', self.nuevo()).status_code, 403)

    def test_crear_con_clave_provisional_que_sirve_para_entrar(self):
        respuesta = self.enviar(self.dueno, 'post', '', self.nuevo())
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        datos = respuesta.json()
        self.assertEqual((datos['nombre'], datos['email']), ('Marisol Peña', 'marisol@test.com'))
        self.assertEqual(len(datos['clave_provisional']), 12)
        empleado = Usuario.objects.get(email='marisol@test.com')
        self.assertTrue(empleado.check_password(datos['clave_provisional']))
        self.assertEqual(list(empleado.sedes.all()), [self.sede])

    def test_validaciones(self):
        campos = self.enviar(self.dueno, 'post', '', self.nuevo(email='dueno@test.com', rol='Jefe', sedes=[])).json()['campos']
        self.assertEqual(set(campos), {'email', 'rol', 'sedes'})

    def test_admin_de_una_sede_solo_ve_y_asigna_la_suya(self):
        self.api.force_login(self.admin_norte)
        nombres = {e['nombre'] for e in self.api.get('/api/panel/personal').json()['empleados']}
        self.assertNotIn('cajero.sur@test.com', nombres)
        self.assertNotIn('dueno@test.com', nombres)
        self.assertEqual(self.enviar(self.admin_norte, 'get', f'/{self.cajero_sur.id}').status_code, 404)
        campos = self.enviar(self.admin_norte, 'post', '', self.nuevo(sedes=[str(self.sur.id)])).json()['campos']
        self.assertIn('sedes', campos)
        campos = self.enviar(self.admin_norte, 'post', '', self.nuevo(acceso_todas_sedes=True)).json()['campos']
        self.assertIn('sedes', campos)

    def test_no_se_desactiva_ni_cambia_su_rol(self):
        datos = {**self.nuevo(email='dueno@test.com', rol=Rol.CAJERO, activo=False), 'acceso_todas_sedes': True}
        campos = self.enviar(self.dueno, 'put', f'/{self.dueno.id}', datos).json()['campos']
        self.assertEqual(set(campos), {'rol', 'activo'})
        self.assertEqual(self.enviar(self.dueno, 'delete', f'/{self.dueno.id}').status_code, 409)

    def test_no_desactiva_a_quien_tiene_caja_abierta(self):
        datos = self.nuevo(email=self.cajero.email, activo=False)
        campos = self.enviar(self.dueno, 'put', f'/{self.cajero.id}', datos).json()['campos']
        self.assertIn('Caja 1', campos['activo'])

    def test_eliminar_con_historial_pide_desactivar(self):
        respuesta = self.enviar(self.dueno, 'delete', f'/{self.cajero.id}')  # tiene un turno de caja
        self.assertEqual(respuesta.status_code, 409)
        self.assertIn('Desactívalo', respuesta.json()['detalle'])
        self.assertEqual(self.enviar(self.dueno, 'delete', f'/{self.cajero_sur.id}').status_code, 204)

    def test_restablecer_clave(self):
        clave = self.enviar(self.dueno, 'post', f'/{self.gerente.id}/clave').json()['clave_provisional']
        self.gerente.refresh_from_db()
        self.assertTrue(self.gerente.check_password(clave))

    def test_editar_conserva_sedes_que_el_admin_no_ve(self):
        UsuarioSede.objects.create(usuario=self.gerente, sede=self.sur)
        datos = self.nuevo(email=self.gerente.email, rol=Rol.GERENTE, sedes=[str(self.sede.id)])
        respuesta = self.enviar(self.admin_norte, 'put', f'/{self.gerente.id}', datos)
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.assertEqual(set(self.gerente.sedes.values_list('nombre', flat=True)), {'Norte', 'Sur'})
