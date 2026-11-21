"""Aislamiento de la tabla merma (Fase 3): RLS y claves foráneas compuestas.
Ver tenants/aislamiento.py."""

from django.db import migrations

from tenants.aislamiento import (
    sql_fk_compuesta,
    sql_fk_compuesta_reversa,
    sql_rls,
    sql_rls_reversa,
)

# (tabla, columna, tabla destino)
RELACIONES = [
    ('merma', 'lote_id', 'lote'),
    ('merma', 'usuario_id', 'usuario'),
    ('movimiento_inventario', 'merma_id', 'merma'),
]

SQL = sql_rls('merma') + ''.join(sql_fk_compuesta(*relacion) for relacion in RELACIONES)

SQL_REVERSA = ''.join(
    sql_fk_compuesta_reversa(tabla, columna) for tabla, columna, _ in RELACIONES
) + sql_rls_reversa('merma')


class Migration(migrations.Migration):
    dependencies = [
        ('tenants', '0004_aislamiento_fase2'),
        ('inventario', '0004_merma'),
    ]

    operations = [
        migrations.RunSQL(SQL, SQL_REVERSA),
    ]
