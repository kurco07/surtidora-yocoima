import uuid
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, models
from django.db.models import Q
from django.utils import timezone

from caja.models import MetodoPago
from tenants import contexto
from tenants.models import ModeloTenant, Moneda

CENTAVO = Decimal('0.01')


def redondear(valor):
    return Decimal(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)


class Correlativo(ModeloTenant):
    """Último número usado por cada sede y tipo de documento, para la
    numeración legible (Venta #1, #2…). Ver `Correlativo.siguiente`."""

    class Documento(models.TextChoices):
        VENTA = 'venta', 'Venta'
        ORDEN_COMPRA = 'orden_compra', 'Orden de compra'

    sede = models.ForeignKey('tenants.Sede', on_delete=models.PROTECT, related_name='correlativos')
    documento = models.CharField(max_length=20, choices=Documento.choices)
    ultimo = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'correlativo'
        constraints = [
            models.UniqueConstraint(fields=['sede', 'documento'], name='uq_correlativo_sede_documento'),
        ]

    def __str__(self):
        return f'{self.get_documento_display()} — {self.sede}: {self.ultimo}'

    @staticmethod
    def siguiente(sede, documento):
        """Reserva el siguiente número en una sola operación de la base de
        datos, así dos cajas que venden a la vez nunca reciben el mismo."""
        with connection.cursor() as cursor:
            cursor.execute(
                'INSERT INTO correlativo (id, tenant_id, sede_id, documento, ultimo) '
                'VALUES (%s, %s, %s, %s, 1) '
                'ON CONFLICT (sede_id, documento) DO UPDATE SET ultimo = correlativo.ultimo + 1 '
                'RETURNING ultimo',
                [uuid.uuid7(), sede.tenant_id, sede.id, documento],
            )
            return cursor.fetchone()[0]


class Venta(ModeloTenant):
    """Una venta u orden, de mostrador o de e-commerce. Para registrar una
    venta de mostrador completa (stock, pagos, totales) usar
    `ventas.servicios.registrar_venta_mostrador`."""

    class Canal(models.TextChoices):
        MOSTRADOR = 'mostrador', 'Mostrador'
        ECOMMERCE = 'ecommerce', 'E-commerce'

    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente'
        APROBADO = 'aprobado', 'Aprobado'
        EN_EMPAQUE = 'en_empaque', 'En empaque'
        LISTO_DESPACHO = 'listo_despacho', 'Listo para despacho'
        EN_CAMINO = 'en_camino', 'En camino'
        ENTREGADO = 'entregado', 'Entregado'
        COMPLETADA = 'completada', 'Completada'
        CANCELADA = 'cancelada', 'Cancelada'

    class TipoEntrega(models.TextChoices):
        RETIRO_TIENDA = 'retiro_tienda', 'Retiro en tienda'
        DELIVERY = 'delivery', 'Delivery'

    sede = models.ForeignKey('tenants.Sede', on_delete=models.PROTECT, related_name='ventas')
    numero = models.PositiveIntegerField(editable=False, help_text='Correlativo de la sede.')
    canal = models.CharField(max_length=10, choices=Canal.choices, default=Canal.MOSTRADOR)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.PENDIENTE)
    tipo_entrega = models.CharField(
        max_length=20, choices=TipoEntrega.choices, default=TipoEntrega.RETIRO_TIENDA
    )
    # Vacío en ventas de mostrador a clientes no registrados.
    cliente = models.ForeignKey(
        'clientes.Cliente', on_delete=models.PROTECT, null=True, blank=True, related_name='ventas'
    )
    # Copia fija del tipo de cliente al momento de vender (define los precios).
    tipo_cliente = models.ForeignKey(
        'catalogo.TipoCliente', on_delete=models.PROTECT, related_name='ventas'
    )
    # Vacío si fue 100% autoservicio en el e-commerce.
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='ventas',
        help_text='Cajero que atendió.',
    )
    turno_caja = models.ForeignKey(
        'caja.TurnoCaja', on_delete=models.PROTECT, null=True, blank=True, related_name='ventas'
    )
    # Solo pedidos con delivery (tipo_entrega = delivery).
    direccion_entrega = models.ForeignKey(
        'clientes.DireccionCliente', on_delete=models.PROTECT, null=True, blank=True, related_name='ventas'
    )
    # En USD; se suma al total. Cero en retiro en tienda y en mostrador.
    costo_envio = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    # Pedido online que se paga en efectivo en la caja al retirarlo (sin comprobante).
    pagar_al_retirar = models.BooleanField(default=False)
    moneda = models.CharField(
        max_length=3, choices=Moneda.choices, default=Moneda.USD, help_text='Moneda de los montos.'
    )
    # Fija al momento del pago: no cambia aunque después cambie la tasa del día.
    tasa_cambio_aplicada = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    # POS sin conexión: False mientras la venta vive solo en el dispositivo.
    sincronizado = models.BooleanField(default=True)
    # Nota que escribe el cliente (o el cajero en mostrador). La ve el cliente.
    observaciones = models.TextField(null=True, blank=True)
    # Por qué se rechazó o canceló un pedido online. La ve el cliente.
    motivo_cancelacion = models.CharField(max_length=300, null=True, blank=True)
    # Historial del personal (quién aprobó, rechazó, canceló…). Solo la ve la tienda.
    nota_interna = models.TextField(null=True, blank=True)
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'venta'
        ordering = ['-fecha']
        indexes = [models.Index(fields=['sede', '-fecha'], name='idx_venta_sede_fecha')]
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_venta_tenant_id'),
            models.UniqueConstraint(
                fields=['sede', 'numero'],
                name='uq_venta_numero',
                violation_error_message='Esa sede ya tiene una venta con ese número.',
            ),
            models.CheckConstraint(
                condition=~Q(canal='ecommerce') | Q(cliente__isnull=False),
                name='chk_venta_ecommerce_cliente',
                violation_error_message='Una venta de e-commerce necesita un cliente registrado.',
            ),
            models.CheckConstraint(
                condition=~Q(canal='mostrador') | Q(turno_caja__isnull=False),
                name='chk_venta_mostrador_turno',
                violation_error_message='Una venta de mostrador se registra en un turno de caja.',
            ),
            models.CheckConstraint(
                condition=Q(subtotal__gte=0, total__gte=0, costo_envio__gte=0), name='chk_venta_montos'
            ),
            models.CheckConstraint(
                condition=~Q(tipo_entrega='delivery', canal='ecommerce') | Q(direccion_entrega__isnull=False),
                name='chk_venta_delivery_direccion',
                violation_error_message='Un pedido con delivery necesita la dirección de entrega.',
            ),
            models.CheckConstraint(
                condition=~Q(pagar_al_retirar=True) | Q(tipo_entrega='retiro_tienda'),
                name='chk_venta_pagar_al_retirar',
                violation_error_message='Solo se paga al retirar un pedido con retiro en tienda.',
            ),
        ]

    def __str__(self):
        return f'Venta #{self.numero} — {self.sede}'

    def save(self, *args, **kwargs):
        if self.tenant_id is None:
            self.tenant_id = contexto.tenant_id_actual()
        if self.numero is None:
            self.numero = Correlativo.siguiente(self.sede, Correlativo.Documento.VENTA)
        super().save(*args, **kwargs)

    def total_pagado(self):
        """Lo cobrado menos el vuelto, en USD."""
        cobrado = sum((p.monto_usd for p in self.pagos.all() if p.tipo == Pago.Tipo.COBRO), Decimal(0))
        vuelto = sum((p.monto_usd for p in self.pagos.all() if p.tipo == Pago.Tipo.VUELTO), Decimal(0))
        return cobrado - vuelto


class DetalleVenta(ModeloTenant):
    """Una línea de producto de la venta. Si la cantidad sale de varios
    lotes (FEFO), hay una línea por lote."""

    venta = models.ForeignKey(Venta, on_delete=models.CASCADE, related_name='detalles')
    producto = models.ForeignKey(
        'catalogo.Producto', on_delete=models.PROTECT, related_name='detalles_venta'
    )
    lote = models.ForeignKey(
        'inventario.Lote', on_delete=models.PROTECT, null=True, blank=True, related_name='detalles_venta'
    )
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    # Copia del precio al vender, no una referencia a precio_producto.
    precio_unitario = models.DecimalField(max_digits=14, decimal_places=2)
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        db_table = 'detalle_venta'
        verbose_name = 'detalle de venta'
        verbose_name_plural = 'detalles de venta'
        constraints = [
            models.CheckConstraint(condition=Q(cantidad__gt=0), name='chk_detalle_cantidad'),
            models.CheckConstraint(
                condition=Q(precio_unitario__gte=0, subtotal__gte=0), name='chk_detalle_montos'
            ),
        ]

    def __str__(self):
        return f'{self.cantidad.normalize()} × {self.producto}'

    def save(self, *args, **kwargs):
        self.subtotal = redondear(self.cantidad * self.precio_unitario)
        super().save(*args, **kwargs)


class Pago(ModeloTenant):
    """Un pago de una venta (HU7: se pueden combinar varios). El vuelto que
    se entrega al cliente se registra como un pago de tipo `vuelto`."""

    class Tipo(models.TextChoices):
        COBRO = 'cobro', 'Cobro'
        VUELTO = 'vuelto', 'Vuelto'

    venta = models.ForeignKey(Venta, on_delete=models.CASCADE, related_name='pagos')
    tipo = models.CharField(max_length=10, choices=Tipo.choices, default=Tipo.COBRO)
    metodo_pago = models.CharField(max_length=20, choices=MetodoPago.choices)
    moneda = models.CharField(max_length=3, choices=Moneda.choices)
    monto = models.DecimalField(max_digits=14, decimal_places=2, help_text='En la moneda del pago.')
    tasa_cambio_aplicada = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True, help_text='Obligatoria si es en bolívares.'
    )
    monto_usd = models.DecimalField(
        max_digits=14, decimal_places=2, editable=False, help_text='Equivalente en USD, calculado.'
    )
    referencia = models.CharField(max_length=60, null=True, blank=True)
    comprobante_url = models.URLField(max_length=500, null=True, blank=True)
    validado = models.BooleanField(default=False)
    validado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='pagos_validados',
    )
    fecha = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'pago'
        ordering = ['fecha']
        constraints = [
            models.CheckConstraint(condition=Q(monto__gt=0), name='chk_pago_monto'),
            models.CheckConstraint(
                condition=Q(moneda='USD') | Q(tasa_cambio_aplicada__gt=0),
                name='chk_pago_tasa_bolivares',
                violation_error_message='Un pago en bolívares necesita la tasa de cambio aplicada.',
            ),
            models.CheckConstraint(
                condition=Q(moneda__in=Moneda.values), name='chk_pago_moneda'
            ),
            models.CheckConstraint(
                condition=Q(metodo_pago__in=MetodoPago.values), name='chk_pago_metodo'
            ),
        ]

    def __str__(self):
        return f'{self.get_tipo_display()} {self.monto} {self.moneda} ({self.get_metodo_pago_display()})'

    def save(self, *args, **kwargs):
        if self.moneda == Moneda.USD:
            self.monto_usd = redondear(self.monto)
        elif self.tasa_cambio_aplicada:
            self.monto_usd = redondear(Decimal(self.monto) / Decimal(self.tasa_cambio_aplicada))
        else:
            raise ValidationError('Un pago en bolívares necesita la tasa de cambio aplicada.')
        super().save(*args, **kwargs)


class Carrito(ModeloTenant):
    """Carrito persistente de la tienda online: uno por cliente. No guarda
    precios: se calculan al vuelo (no es un compromiso, es una lista)."""

    cliente = models.OneToOneField('clientes.Cliente', on_delete=models.CASCADE, related_name='carrito')
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'carrito'
        constraints = [models.UniqueConstraint(fields=['tenant', 'id'], name='uq_carrito_tenant_id')]

    def __str__(self):
        return f'Carrito de {self.cliente}'


class DetalleCarrito(ModeloTenant):
    carrito = models.ForeignKey(Carrito, on_delete=models.CASCADE, related_name='detalles')
    producto = models.ForeignKey('catalogo.Producto', on_delete=models.CASCADE, related_name='en_carritos')
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    fecha_agregado = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'detalle_carrito'
        ordering = ['fecha_agregado']
        constraints = [
            models.UniqueConstraint(fields=['carrito', 'producto'], name='uq_detalle_carrito_producto'),
            models.CheckConstraint(condition=Q(cantidad__gt=0), name='chk_detalle_carrito_cantidad'),
        ]

    def __str__(self):
        return f'{self.cantidad.normalize()} × {self.producto}'
