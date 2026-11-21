"""Aislamiento de la tabla fraccionamiento (Fase 3): RLS y claves foráneas
compuestas. Ver tenants/aislamiento.py."""

from django.db import migrations

from tenants.aislamiento import (
    sql_fk_compuesta,
    sql_fk_compuesta_reversa,
    sql_rls,
    sql_rls_reversa,
)

# (tabla, columna, tabla destino)
RELACIONES = [
    ('fraccionamiento', 'lote_origen_id', 'lote'),
    ('fraccionamiento', 'lote_resultante_id', 'lote'),
    ('fraccionamiento', 'usuario_id', 'usuario'),
    ('movimiento_inventario', 'fraccionamiento_id', 'fraccionamiento'),
]

SQL = sql_rls('fraccionamiento') + ''.join(sql_fk_compuesta(*relacion) for relacion in RELACIONES)

SQL_REVERSA = ''.join(
    sql_fk_compuesta_reversa(tabla, columna) for tabla, columna, _ in RELACIONES
) + sql_rls_reversa('fraccionamiento')


class Migration(migrations.Migration):
    dependencies = [
        ('tenants', '0005_aislamiento_merma'),
        ('inventario', '0005_fraccionamiento'),
    ]

    operations = [
        migrations.RunSQL(SQL, SQL_REVERSA),
    ]
