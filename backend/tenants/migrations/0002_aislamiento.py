"""Aislamiento entre empresas en PostgreSQL: RLS en cada tabla con tenant y
claves foráneas compuestas (tenant_id, id) para que nada apunte a datos de
otra empresa. Ver tenants/aislamiento.py."""

from django.db import migrations

from tenants.aislamiento import (
    FUNCIONES,
    FUNCIONES_REVERSA,
    sql_fk_compuesta,
    sql_fk_compuesta_reversa,
    sql_rls,
    sql_rls_reversa,
)

# Tablas con RLS por tenant_id. `usuario` no está: el login tiene que buscar
# usuarios antes de saber su empresa (como auth.users en Supabase).
TABLAS_CON_TENANT = [
    'sede',
    'personalizacion_marca',
    'suscripcion',
    'categoria_producto',
    'marca',
    'producto',
    'precio_producto',
    'proveedor',
    'lote',
    'movimiento_inventario',
]

# (tabla, columna, tabla destino)
RELACIONES = [
    ('usuario', 'sede_id', 'sede'),
    ('categoria_producto', 'categoria_padre_id', 'categoria_producto'),
    ('producto', 'categoria_id', 'categoria_producto'),
    ('producto', 'marca_id', 'marca'),
    ('producto', 'producto_base_id', 'producto'),
    ('precio_producto', 'producto_id', 'producto'),
    ('lote', 'sede_id', 'sede'),
    ('lote', 'producto_id', 'producto'),
    ('lote', 'proveedor_id', 'proveedor'),
    ('movimiento_inventario', 'lote_id', 'lote'),
    ('movimiento_inventario', 'usuario_id', 'usuario'),
]

SQL = (
    FUNCIONES
    # La tabla tenant se filtra por su propio id.
    + sql_rls('tenant', columna='id')
    + ''.join(sql_rls(tabla) for tabla in TABLAS_CON_TENANT)
    + ''.join(sql_fk_compuesta(*relacion) for relacion in RELACIONES)
)

SQL_REVERSA = (
    ''.join(sql_fk_compuesta_reversa(tabla, columna) for tabla, columna, _ in RELACIONES)
    + ''.join(sql_rls_reversa(tabla) for tabla in [*TABLAS_CON_TENANT, 'tenant'])
    + FUNCIONES_REVERSA
)


class Migration(migrations.Migration):
    dependencies = [
        ('tenants', '0001_initial'),
        ('usuarios', '0002_roles_iniciales'),
        ('catalogo', '0002_tipos_cliente_iniciales'),
        ('proveedores', '0001_initial'),
        ('inventario', '0002_initial'),
    ]

    operations = [
        migrations.RunSQL(SQL, SQL_REVERSA),
    ]
