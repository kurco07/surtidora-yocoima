from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from catalogo.models import Producto
from proveedores.models import Proveedor
from tenants.models import ModeloTenant, Sede


class TipoMovimiento(models.TextChoices):
    ENTRADA = 'entrada', 'Entrada'
    VENTA = 'venta', 'Venta'
    MERMA = 'merma', 'Merma'
    FRACCIONAMIENTO_SALIDA = 'fraccionamiento_salida', 'Fraccionamiento (salida)'
    FRACCIONAMIENTO_ENTRADA = 'fraccionamiento_entrada', 'Fraccionamiento (entrada)'
    AJUSTE = 'ajuste', 'Ajuste'


class Lote(ModeloTenant):
    """Cada remesa física de un producto, en una sede concreta. El stock de un
    producto en una sede es la suma de `cantidad_actual` de sus lotes ahí."""

    sede = models.ForeignKey(Sede, on_delete=models.PROTECT, related_name='lotes')
    producto = models.ForeignKey(Producto, on_delete=models.PROTECT, related_name='lotes')
    # Nullable: los lotes que salen de un fraccionamiento no tienen proveedor.
    proveedor = models.ForeignKey(
        Proveedor, on_delete=models.PROTECT, null=True, blank=True, related_name='lotes'
    )
    numero_lote = models.CharField(max_length=60)
    fecha_ingreso = models.DateField()
    # Nullable: hay insumos no perecederos (ej. herramientas) sin vencimiento.
    fecha_vencimiento = models.DateField(null=True, blank=True)
    cantidad_inicial = models.DecimalField(max_digits=12, decimal_places=3)
    # Se actualiza con cada fila nueva en movimiento_inventario para este lote.
    cantidad_actual = models.DecimalField(max_digits=12, decimal_places=3)
    costo_unitario = models.DecimalField(max_digits=14, decimal_places=4)

    class Meta:
        db_table = 'lote'
        indexes = [
            # FEFO: en una sede, los lotes de un producto ordenados por vencimiento.
            models.Index(
                fields=['sede', 'producto', 'fecha_vencimiento'],
                name='idx_lote_sede_producto_venc',
            ),
        ]
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_lote_tenant_id'),
            models.CheckConstraint(
                condition=Q(cantidad_actual__gte=0), name='chk_lote_cantidad_actual'
            ),
            models.CheckConstraint(
                condition=Q(cantidad_inicial__gt=0), name='chk_lote_cantidad_inicial'
            ),
            models.CheckConstraint(
                condition=Q(costo_unitario__gte=0), name='chk_lote_costo_unitario'
            ),
        ]

    def __str__(self):
        return f'{self.producto} — lote {self.numero_lote} ({self.sede})'


class CausaMerma(models.TextChoices):
    VENCIDO = 'vencido', 'Vencido'
    DANADO = 'dañado', 'Dañado'
    DEFECTUOSO = 'defectuoso', 'Defectuoso'
    OTRO = 'otro', 'Otro'


class Merma(ModeloTenant):
    """Baja de inventario por vencimiento, daño o defecto (HU11). Cada merma
    deja un movimiento de tipo `merma` que descuenta el lote."""

    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name='mermas')
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='mermas')
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    causa = models.CharField(max_length=20, choices=CausaMerma.choices)
    observaciones = models.TextField(null=True, blank=True)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'merma'
        ordering = ['-fecha']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_merma_tenant_id'),
            models.CheckConstraint(condition=Q(cantidad__gt=0), name='chk_merma_cantidad'),
            models.CheckConstraint(condition=Q(causa__in=CausaMerma.values), name='chk_merma_causa'),
        ]

    def __str__(self):
        return f'Merma {self.cantidad} ({self.get_causa_display()}) — {self.lote}'


class Fraccionamiento(ModeloTenant):
    """Reempaque (HU10): un lote grande (el saco) se divide en unidades de una
    presentación (las bolsas). El lote resultante hereda el código y el
    vencimiento del lote origen. Deja dos movimientos: la salida del saco y la
    entrada de las bolsas."""

    lote_origen = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name='fraccionamientos')
    lote_resultante = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name='fraccionamientos_origen')
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='fraccionamientos'
    )
    # En la unidad del lote origen (ej. kg); puede ser más que lo teórico si hubo pérdida.
    cantidad_origen_consumida = models.DecimalField(max_digits=12, decimal_places=3)
    # En unidades de la presentación (ej. 20 bolsas).
    cantidad_resultante_generada = models.DecimalField(max_digits=12, decimal_places=3)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'fraccionamiento'
        ordering = ['-fecha']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_fraccionamiento_tenant_id'),
            models.CheckConstraint(
                condition=Q(cantidad_origen_consumida__gt=0) & Q(cantidad_resultante_generada__gt=0),
                name='chk_fraccionamiento_cantidades',
            ),
            models.CheckConstraint(
                condition=~Q(lote_origen=models.F('lote_resultante')), name='chk_fraccionamiento_lotes_distintos'
            ),
        ]

    def __str__(self):
        return f'{self.lote_origen} → {self.cantidad_resultante_generada} de {self.lote_resultante.producto}'


class MovimientoInventario(ModeloTenant):
    """Libro de auditoría: cada cambio de cantidad en un lote queda aquí.
    La sede es la del lote."""

    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name='movimientos')
    # Nullable: una venta de e-commerce 100% autoservicio no tiene usuario interno.
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='movimientos_inventario',
    )
    # Qué evento causó el movimiento: nunca más de uno lleno por fila.
    venta = models.ForeignKey(
        'ventas.Venta',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='movimientos_inventario',
    )
    merma = models.ForeignKey(
        Merma, on_delete=models.PROTECT, null=True, blank=True, related_name='movimientos'
    )
    fraccionamiento = models.ForeignKey(
        Fraccionamiento, on_delete=models.PROTECT, null=True, blank=True, related_name='movimientos'
    )
    tipo_movimiento = models.CharField(max_length=30, choices=TipoMovimiento.choices)
    # Positivo para entradas, negativo para salidas (venta, merma, fraccionamiento_salida).
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    # Motivo de un ajuste manual (ej. corrección de conteo físico).
    observaciones = models.TextField(null=True, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'movimiento_inventario'
        verbose_name = 'movimiento de inventario'
        verbose_name_plural = 'movimientos de inventario'
        constraints = [
            models.CheckConstraint(
                condition=Q(tipo_movimiento__in=TipoMovimiento.values),
                name='chk_movimiento_tipo',
            ),
            models.CheckConstraint(
                condition=~(Q(venta_id__isnull=False) & Q(merma_id__isnull=False))
                & ~(Q(venta_id__isnull=False) & Q(fraccionamiento_id__isnull=False))
                & ~(Q(merma_id__isnull=False) & Q(fraccionamiento_id__isnull=False)),
                name='chk_movimiento_un_solo_origen',
            ),
        ]

    def __str__(self):
        return f'{self.get_tipo_movimiento_display()} {self.cantidad} — {self.lote}'
