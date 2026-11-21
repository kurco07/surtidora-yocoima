"""Aislamiento de las tablas de sedes: RLS y claves foráneas compuestas.
Ver tenants/aislamiento.py y la migración 0002_aislamiento."""

from django.db import migrations

from tenants.aislamiento import (
    sql_fk_compuesta,
    sql_fk_compuesta_reversa,
    sql_rls,
    sql_rls_reversa,
)

TABLAS_CON_TENANT = ['producto_sede', 'usuario_sede']

# (tabla, columna, tabla destino)
RELACIONES = [
    ('producto_sede', 'producto_id', 'producto'),
    ('producto_sede', 'sede_id', 'sede'),
    ('usuario_sede', 'usuario_id', 'usuario'),
    ('usuario_sede', 'sede_id', 'sede'),
    ('precio_producto', 'sede_id', 'sede'),
]

SQL = ''.join(sql_rls(tabla) for tabla in TABLAS_CON_TENANT) + ''.join(
    sql_fk_compuesta(*relacion) for relacion in RELACIONES
)

SQL_REVERSA = ''.join(
    sql_fk_compuesta_reversa(tabla, columna) for tabla, columna, _ in RELACIONES
) + ''.join(sql_rls_reversa(tabla) for tabla in TABLAS_CON_TENANT)


class Migration(migrations.Migration):
    dependencies = [
        ('tenants', '0002_aislamiento'),
        ('catalogo', '0003_sedes'),
        ('usuarios', '0003_sedes'),
    ]

    operations = [
        migrations.RunSQL(SQL, SQL_REVERSA),
    ]
