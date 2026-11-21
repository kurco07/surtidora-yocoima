"""venta_id pasa de ser un UUID suelto a una clave foránea a venta.

La columna ya existe (venta_id): solo se le agrega la restricción en la base
de datos, así no se pierden datos ni la regla chk_movimiento_un_solo_origen,
que usa esa columna. En el estado de Django se reemplaza el campo."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('inventario', '0002_initial'),
        ('ventas', '0001_initial'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    'ALTER TABLE movimiento_inventario ADD CONSTRAINT movimiento_inventario_venta_id_fk '
                    'FOREIGN KEY (venta_id) REFERENCES venta (id) DEFERRABLE INITIALLY DEFERRED;'
                    'CREATE INDEX movimiento_inventario_venta_id_idx ON movimiento_inventario (venta_id);',
                    'DROP INDEX IF EXISTS movimiento_inventario_venta_id_idx;'
                    'ALTER TABLE movimiento_inventario DROP CONSTRAINT IF EXISTS movimiento_inventario_venta_id_fk;',
                ),
            ],
            state_operations=[
                migrations.RemoveField(model_name='movimientoinventario', name='venta_id'),
                migrations.AddField(
                    model_name='movimientoinventario',
                    name='venta',
                    field=models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='movimientos_inventario',
                        to='ventas.venta',
                    ),
                ),
            ],
        ),
    ]
