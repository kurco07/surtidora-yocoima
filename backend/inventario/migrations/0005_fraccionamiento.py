"""Fase 3 (resto): tabla fraccionamiento (HU10).

fraccionamiento_id pasa de UUID suelto a clave foránea, igual que venta_id
(0003) y merma_id (0004): la columna ya existe y solo se le agrega la
restricción, así se conserva chk_movimiento_un_solo_origen."""

import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

import tenants.contexto


class Migration(migrations.Migration):
    dependencies = [
        ('inventario', '0004_merma'),
        ('tenants', '0005_aislamiento_merma'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='Fraccionamiento',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid7, editable=False, primary_key=True, serialize=False)),
                ('cantidad_origen_consumida', models.DecimalField(decimal_places=3, max_digits=12)),
                ('cantidad_resultante_generada', models.DecimalField(decimal_places=3, max_digits=12)),
                ('fecha', models.DateTimeField(default=django.utils.timezone.now)),
                (
                    'lote_origen',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='fraccionamientos',
                        to='inventario.lote',
                    ),
                ),
                (
                    'lote_resultante',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='fraccionamientos_origen',
                        to='inventario.lote',
                    ),
                ),
                (
                    'tenant',
                    models.ForeignKey(
                        default=tenants.contexto.tenant_id_actual,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='+',
                        to='tenants.tenant',
                        verbose_name='empresa',
                    ),
                ),
                (
                    'usuario',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='fraccionamientos',
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={'db_table': 'fraccionamiento', 'ordering': ['-fecha']},
        ),
        migrations.AddConstraint(
            model_name='fraccionamiento',
            constraint=models.UniqueConstraint(fields=('tenant', 'id'), name='uq_fraccionamiento_tenant_id'),
        ),
        migrations.AddConstraint(
            model_name='fraccionamiento',
            constraint=models.CheckConstraint(
                condition=models.Q(('cantidad_origen_consumida__gt', 0), ('cantidad_resultante_generada__gt', 0)),
                name='chk_fraccionamiento_cantidades',
            ),
        ),
        migrations.AddConstraint(
            model_name='fraccionamiento',
            constraint=models.CheckConstraint(
                condition=models.Q(('lote_origen', models.F('lote_resultante')), _negated=True),
                name='chk_fraccionamiento_lotes_distintos',
            ),
        ),
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    'ALTER TABLE movimiento_inventario ADD CONSTRAINT movimiento_inventario_fraccionamiento_id_fk '
                    'FOREIGN KEY (fraccionamiento_id) REFERENCES fraccionamiento (id) DEFERRABLE INITIALLY DEFERRED;'
                    'CREATE INDEX movimiento_inventario_fraccionamiento_id_idx '
                    'ON movimiento_inventario (fraccionamiento_id);',
                    'DROP INDEX IF EXISTS movimiento_inventario_fraccionamiento_id_idx;'
                    'ALTER TABLE movimiento_inventario '
                    'DROP CONSTRAINT IF EXISTS movimiento_inventario_fraccionamiento_id_fk;',
                ),
            ],
            state_operations=[
                migrations.RemoveField(model_name='movimientoinventario', name='fraccionamiento_id'),
                migrations.AddField(
                    model_name='movimientoinventario',
                    name='fraccionamiento',
                    field=models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='movimientos',
                        to='inventario.fraccionamiento',
                    ),
                ),
            ],
        ),
    ]
