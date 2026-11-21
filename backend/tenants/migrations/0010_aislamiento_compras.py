"""Aislamiento de las órdenes de compra (Fase 6, parte manual): RLS y claves
foráneas compuestas. Ver tenants/aislamiento.py."""

from django.db import migrations

from tenants.aislamiento import (
    sql_fk_compuesta,
    sql_fk_compuesta_reversa,
    sql_rls,
    sql_rls_reversa,
)

TABLAS_CON_TENANT = ['orden_compra', 'detalle_orden_compra']

# (tabla, columna, tabla destino)
RELACIONES = [
    ('proveedor', 'categoria_principal_id', 'categoria_producto'),
    ('orden_compra', 'proveedor_id', 'proveedor'),
    ('orden_compra', 'sede_id', 'sede'),
    ('orden_compra', 'solicitada_por_id', 'usuario'),
    ('orden_compra', 'revisada_por_id', 'usuario'),
    ('orden_compra', 'recibida_por_id', 'usuario'),
    ('detalle_orden_compra', 'orden_id', 'orden_compra'),
    ('detalle_orden_compra', 'producto_id', 'producto'),
]

SQL = ''.join(sql_rls(tabla) for tabla in TABLAS_CON_TENANT) + ''.join(
    sql_fk_compuesta(*relacion) for relacion in RELACIONES
)

SQL_REVERSA = ''.join(
    sql_fk_compuesta_reversa(tabla, columna) for tabla, columna, _ in RELACIONES
) + ''.join(sql_rls_reversa(tabla) for tabla in TABLAS_CON_TENANT)


class Migration(migrations.Migration):
    dependencies = [
        ('tenants', '0009_configuracion_pedidos_y_negocio'),
        ('proveedores', '0002_ordenes_compra'),
    ]

    operations = [
        migrations.RunSQL(SQL, SQL_REVERSA),
    ]
