"""Cierre de turno y arqueo multimoneda desde el POS (HU12)."""

import json
from decimal import Decimal as D

from django.test import Client

from caja.models import TurnoCaja
from ventas.tests import VentaTestCase


class CierrePosTest(VentaTestCase):
    def setUp(self):
        super().setUp()
        # 1 kg de cacao ($10): paga $20 en efectivo, recibe $10 de vuelto.
        self.vender([(self.cacao, 1)], [self.efectivo('20.00'), self.efectivo('10.00', tipo='vuelto')])
        # 2 cajas ($3): pago móvil de Bs 108 (tasa 36).
        self.vender(
            [(self.caja_torta, 2)],
            [{'metodo_pago': 'pago_movil', 'moneda': 'VES', 'monto': D('108.00'), 'tipo': 'cobro'}],
        )
        self.api = Client()
        self.api.force_login(self.cajero)

    def cerrar(self, conteos, observaciones=''):
        cuerpo = {
            'conteos': [{'metodo_pago': m, 'moneda': mo, 'monto': monto} for (m, mo), monto in conteos.items()],
            'observaciones': observaciones,
        }
        return self.api.post('/api/pos/cierre', json.dumps(cuerpo), content_type='application/json')

    def test_resumen_del_turno_abierto(self):
        datos = self.api.get('/api/pos/cierre').json()
        self.assertEqual(datos['ventas'], {'cantidad': 2, 'total': '13.00', 'cobrado_usd': '13.00'})
        lineas = {l['clave']: l for l in datos['lineas']}
        self.assertEqual(list(lineas), ['efectivo:USD', 'pago_movil:VES'])
        efectivo = lineas['efectivo:USD']
        self.assertEqual(
            (efectivo['apertura'], efectivo['cobros'], efectivo['vueltos'], efectivo['esperado']),
            ('20.00', '20.00', '10.00', '30.00'),
        )
        self.assertEqual(lineas['pago_movil:VES']['esperado'], '108.00')
        self.assertIsNone(efectivo['contado'])

    def test_cerrar_con_diferencia(self):
        respuesta = self.cerrar({('efectivo', 'USD'): '28.50', ('pago_movil', 'VES'): '108'}, 'Faltó $1.50')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        datos = respuesta.json()
        self.assertEqual(datos['turno']['estado'], 'cerrado')
        self.assertEqual(datos['turno']['observaciones'], 'Faltó $1.50')
        lineas = {l['clave']: l for l in datos['lineas']}
        self.assertEqual(lineas['efectivo:USD']['diferencia'], '-1.50')
        self.assertEqual(lineas['pago_movil:VES']['diferencia'], '0.00')
        self.turno.refresh_from_db()
        self.assertEqual(self.turno.estado, TurnoCaja.Estado.CERRADO)
        # Ya no hay turno: el POS vuelve a "Abrir caja".
        self.assertIsNone(self.api.get('/api/pos/estado').json()['turno'])

    def test_falta_contar_una_linea(self):
        respuesta = self.cerrar({('efectivo', 'USD'): '30'})
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(set(respuesta.json()['campos']), {'pago_movil:VES'})
        self.turno.refresh_from_db()
        self.assertEqual(self.turno.estado, TurnoCaja.Estado.ABIERTO)

    def test_monto_invalido(self):
        respuesta = self.cerrar({('efectivo', 'USD'): '-5', ('pago_movil', 'VES'): 'abc'})
        self.assertEqual(set(respuesta.json()['campos']), {'efectivo:USD', 'pago_movil:VES'})

    def test_sin_turno(self):
        self.cerrar({('efectivo', 'USD'): '30', ('pago_movil', 'VES'): '108'})
        self.assertEqual(self.api.get('/api/pos/cierre').status_code, 409)
