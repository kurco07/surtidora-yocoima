"""Aislamiento de las tablas de la tienda online (Fase 4): RLS y claves
foráneas compuestas. Ver tenants/aislamiento.py."""

from django.db import migrations

from tenants.aislamiento import (
    sql_fk_compuesta,
    sql_fk_compuesta_reversa,
    sql_rls,
    sql_rls_reversa,
)

TABLAS_CON_TENANT = ['direccion_cliente', 'carrito', 'detalle_carrito', 'configuracion_tienda']

# (tabla, columna, tabla destino)
RELACIONES = [
    ('direccion_cliente', 'cliente_id', 'cliente'),
    ('carrito', 'cliente_id', 'cliente'),
    ('detalle_carrito', 'carrito_id', 'carrito'),
    ('detalle_carrito', 'producto_id', 'producto'),
    ('venta', 'direccion_entrega_id', 'direccion_cliente'),
]

SQL = ''.join(sql_rls(tabla) for tabla in TABLAS_CON_TENANT) + ''.join(
    sql_fk_compuesta(*relacion) for relacion in RELACIONES
)

SQL_REVERSA = ''.join(
    sql_fk_compuesta_reversa(tabla, columna) for tabla, columna, _ in RELACIONES
) + ''.join(sql_rls_reversa(tabla) for tabla in TABLAS_CON_TENANT)


class Migration(migrations.Migration):
    dependencies = [
        ('tenants', '0007_configuraciontienda'),
        ('clientes', '0003_direccioncliente'),
        ('ventas', '0002_carrito_pedido_online'),
    ]

    operations = [
        migrations.RunSQL(SQL, SQL_REVERSA),
    ]
