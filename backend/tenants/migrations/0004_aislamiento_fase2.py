"""Aislamiento de las tablas de la Fase 2 (clientes, caja y ventas): RLS y
claves foráneas compuestas. Ver tenants/aislamiento.py."""

from django.db import migrations

from tenants.aislamiento import (
    sql_fk_compuesta,
    sql_fk_compuesta_reversa,
    sql_rls,
    sql_rls_reversa,
)

TABLAS_CON_TENANT = [
    'cliente',
    'tasa_cambio',
    'caja',
    'turno_caja',
    'turno_caja_detalle',
    'correlativo',
    'venta',
    'detalle_venta',
    'pago',
]

# (tabla, columna, tabla destino)
RELACIONES = [
    ('tasa_cambio', 'sede_id', 'sede'),
    ('tasa_cambio', 'usuario_id', 'usuario'),
    ('caja', 'sede_id', 'sede'),
    ('turno_caja', 'caja_id', 'caja'),
    ('turno_caja', 'usuario_id', 'usuario'),
    ('turno_caja_detalle', 'turno_id', 'turno_caja'),
    ('correlativo', 'sede_id', 'sede'),
    ('venta', 'sede_id', 'sede'),
    ('venta', 'cliente_id', 'cliente'),
    ('venta', 'usuario_id', 'usuario'),
    ('venta', 'turno_caja_id', 'turno_caja'),
    ('detalle_venta', 'venta_id', 'venta'),
    ('detalle_venta', 'producto_id', 'producto'),
    ('detalle_venta', 'lote_id', 'lote'),
    ('pago', 'venta_id', 'venta'),
    ('pago', 'validado_por_id', 'usuario'),
    ('movimiento_inventario', 'venta_id', 'venta'),
]

SQL = ''.join(sql_rls(tabla) for tabla in TABLAS_CON_TENANT) + ''.join(
    sql_fk_compuesta(*relacion) for relacion in RELACIONES
)

SQL_REVERSA = ''.join(
    sql_fk_compuesta_reversa(tabla, columna) for tabla, columna, _ in RELACIONES
) + ''.join(sql_rls_reversa(tabla) for tabla in TABLAS_CON_TENANT)


class Migration(migrations.Migration):
    dependencies = [
        ('tenants', '0003_aislamiento_sedes'),
        ('clientes', '0001_initial'),
        ('caja', '0001_initial'),
        ('ventas', '0001_initial'),
        ('inventario', '0003_movimiento_venta'),
    ]

    operations = [
        migrations.RunSQL(SQL, SQL_REVERSA),
    ]
