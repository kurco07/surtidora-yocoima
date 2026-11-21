"""SQL del aislamiento entre empresas en PostgreSQL.

Lo usa la migración tenants/0002_aislamiento. Cuando se agreguen modelos con
tenant en fases siguientes, su migración debe llamar a estas mismas
funciones (`sql_rls` para la tabla y `sql_fk_compuesta` por cada relación);
el test `test_todas_las_tablas_con_tenant_tienen_rls` avisa si se olvida.
"""

FUNCIONES = """
CREATE OR REPLACE FUNCTION app_tenant_id() RETURNS uuid
LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid
$$;

CREATE OR REPLACE FUNCTION app_es_plataforma() RETURNS boolean
LANGUAGE sql STABLE AS $$
    SELECT COALESCE(current_setting('app.es_plataforma', true), '') = 'on'
$$;
"""

FUNCIONES_REVERSA = """
DROP FUNCTION IF EXISTS app_tenant_id();
DROP FUNCTION IF EXISTS app_es_plataforma();
"""


def sql_rls(tabla, columna='tenant_id'):
    """Activa RLS en la tabla. FORCE hace que aplique también al dueño de la
    tabla (el usuario con el que se conecta Django)."""
    condicion = f'app_es_plataforma() OR {columna} = app_tenant_id()'
    return (
        f'ALTER TABLE {tabla} ENABLE ROW LEVEL SECURITY;\n'
        f'ALTER TABLE {tabla} FORCE ROW LEVEL SECURITY;\n'
        f'CREATE POLICY aislamiento_tenant ON {tabla} '
        f'USING ({condicion}) WITH CHECK ({condicion});\n'
    )


def sql_rls_reversa(tabla):
    return (
        f'DROP POLICY IF EXISTS aislamiento_tenant ON {tabla};\n'
        f'ALTER TABLE {tabla} NO FORCE ROW LEVEL SECURITY;\n'
        f'ALTER TABLE {tabla} DISABLE ROW LEVEL SECURITY;\n'
    )


def sql_fk_compuesta(tabla, columna, tabla_destino):
    """Clave foránea (tenant_id, columna) -> destino(tenant_id, id): impide que
    una fila apunte a un registro de otra empresa. Si `columna` es NULL no se
    comprueba (MATCH SIMPLE), así sirve para relaciones opcionales."""
    nombre = f'fk_{tabla}_{columna}_mismo_tenant'
    return (
        f'ALTER TABLE {tabla} ADD CONSTRAINT {nombre} '
        f'FOREIGN KEY (tenant_id, {columna}) REFERENCES {tabla_destino} (tenant_id, id) '
        f'DEFERRABLE INITIALLY DEFERRED;\n'
    )


def sql_fk_compuesta_reversa(tabla, columna):
    return f'ALTER TABLE {tabla} DROP CONSTRAINT IF EXISTS fk_{tabla}_{columna}_mismo_tenant;\n'
