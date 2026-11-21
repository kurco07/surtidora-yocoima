from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from tenants.models import ModeloTenant


class Proveedor(ModeloTenant):
    nombre = models.CharField(max_length=150)
    rif = models.CharField(max_length=30, null=True, blank=True)
    telefono = models.CharField(max_length=30, null=True, blank=True)
    email = models.EmailField(max_length=150, null=True, blank=True)
    direccion = models.TextField(null=True, blank=True)
    # Para filtrar en la pantalla de Proveedores (ej. Chocolatería).
    categoria_principal = models.ForeignKey(
        'catalogo.CategoriaProducto', on_delete=models.SET_NULL, null=True, blank=True, related_name='proveedores'
    )
    entrega_estimada = models.CharField(max_length=60, null=True, blank=True, help_text='Ej. 48 horas.')
    forma_pago = models.CharField(max_length=80, null=True, blank=True, help_text='Ej. Crédito 15 días.')
    nota = models.TextField(null=True, blank=True, help_text='Ej. Requiere pedido mínimo de $200.')
    # Inactivo: no se le hacen órdenes ni se elige al recibir mercancía (el historial queda).
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = 'proveedor'
        verbose_name = 'proveedor'
        verbose_name_plural = 'proveedores'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_proveedor_tenant_id'),
        ]

    def __str__(self):
        return self.nombre


class OrdenCompra(ModeloTenant):
    """Pedido formal a un proveedor, para una sede. Al recibirla se crean los
    lotes (entrada de inventario) con lo que realmente llegó."""

    class Estado(models.TextChoices):
        BORRADOR = 'borrador', 'Borrador'
        PENDIENTE = 'pendiente', 'Pendiente de aprobación'
        APROBADA = 'aprobada', 'Aprobada'
        RECHAZADA = 'rechazada', 'Rechazada'
        RECIBIDA = 'recibida', 'Recibida'
        CANCELADA = 'cancelada', 'Cancelada'

    proveedor = models.ForeignKey(Proveedor, on_delete=models.PROTECT, related_name='ordenes')
    # Dónde se recibe la mercancía (los lotes son por sede).
    sede = models.ForeignKey('tenants.Sede', on_delete=models.PROTECT, related_name='ordenes_compra')
    numero = models.PositiveIntegerField(editable=False, help_text='Correlativo de la sede (OC-0001).')
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.BORRADOR)
    total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    solicitada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='ordenes_solicitadas'
    )
    revisada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='ordenes_revisadas'
    )
    recibida_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name='ordenes_recibidas'
    )
    nota = models.TextField(null=True, blank=True)
    comentario_revision = models.TextField(null=True, blank=True, help_text='Al aprobar o rechazar.')
    fecha = models.DateTimeField(default=timezone.now)
    fecha_recepcion = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'orden_compra'
        verbose_name = 'orden de compra'
        verbose_name_plural = 'órdenes de compra'
        ordering = ['-fecha']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_orden_compra_tenant_id'),
            models.UniqueConstraint(fields=['sede', 'numero'], name='uq_orden_compra_numero'),
            models.CheckConstraint(condition=Q(total__gte=0), name='chk_orden_compra_total'),
            models.CheckConstraint(
                condition=Q(estado__in=['borrador', 'pendiente', 'aprobada', 'rechazada', 'recibida', 'cancelada']),
                name='chk_orden_compra_estado',
            ),
        ]

    def __str__(self):
        return f'{self.codigo} — {self.proveedor}'

    @property
    def codigo(self):
        return f'OC-{self.numero:04d}'

    def save(self, *args, **kwargs):
        if self.numero is None:
            from ventas.models import Correlativo

            self.numero = Correlativo.siguiente(self.sede, Correlativo.Documento.ORDEN_COMPRA)
        super().save(*args, **kwargs)


class DetalleOrdenCompra(ModeloTenant):
    orden = models.ForeignKey(OrdenCompra, on_delete=models.CASCADE, related_name='detalles')
    producto = models.ForeignKey('catalogo.Producto', on_delete=models.PROTECT, related_name='detalles_compra')
    # Se llena cuando las sugerencias de la IA existan (Fase 6); hoy vacío.
    sugerencia_compra_id = models.UUIDField(null=True, blank=True)
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    costo_unitario = models.DecimalField(max_digits=14, decimal_places=4, help_text='Costo pactado (USD).')
    # Lo que realmente llegó al recibir (puede ser menos o cero).
    cantidad_recibida = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)

    class Meta:
        db_table = 'detalle_orden_compra'
        verbose_name = 'línea de orden de compra'
        verbose_name_plural = 'líneas de órdenes de compra'
        constraints = [
            models.UniqueConstraint(fields=['orden', 'producto'], name='uq_detalle_orden_producto'),
            models.CheckConstraint(condition=Q(cantidad__gt=0), name='chk_detalle_orden_cantidad'),
            models.CheckConstraint(condition=Q(costo_unitario__gte=0), name='chk_detalle_orden_costo'),
            models.CheckConstraint(
                condition=Q(cantidad_recibida__isnull=True) | Q(cantidad_recibida__gte=0),
                name='chk_detalle_orden_recibida',
            ),
        ]

    def __str__(self):
        return f'{self.cantidad.normalize()} × {self.producto}'

    @property
    def subtotal(self):
        return (self.cantidad * self.costo_unitario).quantize(self.costo_unitario.__class__('0.01'))
