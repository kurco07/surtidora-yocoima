"""Fase 3 (parte): tabla merma y motivo de los ajustes manuales.

merma_id pasa de UUID suelto a clave foránea a merma, igual que se hizo con
venta_id en 0003: la columna ya existe y solo se le agrega la restricción,
así se conserva chk_movimiento_un_solo_origen (que usa esa columna)."""

import uuid

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

import tenants.contexto


class Migration(migrations.Migration):
    dependencies = [
        ('inventario', '0003_movimiento_venta'),
        ('tenants', '0004_aislamiento_fase2'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='movimientoinventario',
            name='observaciones',
            field=models.TextField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name='Merma',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid7, editable=False, primary_key=True, serialize=False)),
                ('cantidad', models.DecimalField(decimal_places=3, max_digits=12)),
                (
                    'causa',
                    models.CharField(
                        choices=[
                            ('vencido', 'Vencido'),
                            ('dañado', 'Dañado'),
                            ('defectuoso', 'Defectuoso'),
                            ('otro', 'Otro'),
                        ],
                        max_length=20,
                    ),
                ),
                ('observaciones', models.TextField(blank=True, null=True)),
                ('fecha', models.DateTimeField(default=django.utils.timezone.now)),
                (
                    'lote',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, related_name='mermas', to='inventario.lote'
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
                        related_name='mermas',
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={'db_table': 'merma', 'ordering': ['-fecha']},
        ),
        migrations.AddConstraint(
            model_name='merma',
            constraint=models.UniqueConstraint(fields=('tenant', 'id'), name='uq_merma_tenant_id'),
        ),
        migrations.AddConstraint(
            model_name='merma',
            constraint=models.CheckConstraint(condition=models.Q(('cantidad__gt', 0)), name='chk_merma_cantidad'),
        ),
        migrations.AddConstraint(
            model_name='merma',
            constraint=models.CheckConstraint(
                condition=models.Q(('causa__in', ['vencido', 'dañado', 'defectuoso', 'otro'])),
                name='chk_merma_causa',
            ),
        ),
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    'ALTER TABLE movimiento_inventario ADD CONSTRAINT movimiento_inventario_merma_id_fk '
                    'FOREIGN KEY (merma_id) REFERENCES merma (id) DEFERRABLE INITIALLY DEFERRED;'
                    'CREATE INDEX movimiento_inventario_merma_id_idx ON movimiento_inventario (merma_id);',
                    'DROP INDEX IF EXISTS movimiento_inventario_merma_id_idx;'
                    'ALTER TABLE movimiento_inventario DROP CONSTRAINT IF EXISTS movimiento_inventario_merma_id_fk;',
                ),
            ],
            state_operations=[
                migrations.RemoveField(model_name='movimientoinventario', name='merma_id'),
                migrations.AddField(
                    model_name='movimientoinventario',
                    name='merma',
                    field=models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='movimientos',
                        to='inventario.merma',
                    ),
                ),
            ],
        ),
    ]
