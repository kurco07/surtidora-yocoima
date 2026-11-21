from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from tenants.models import ModeloTenant, Moneda, normalizar_texto


class MetodoPago(models.TextChoices):
    EFECTIVO = 'efectivo', 'Efectivo'
    PAGO_MOVIL = 'pago_movil', 'Pago móvil'
    TARJETA = 'tarjeta', 'Tarjeta'
    ZELLE = 'zelle', 'Zelle'
    TRANSFERENCIA = 'transferencia', 'Transferencia'


class TasaCambio(ModeloTenant):
    """Tasa (bolívares por dólar) que fija cada sede. Puede cambiar varias
    veces al día: rige la última con `vigente_desde` anterior al momento de
    la venta. Ver `TasaCambio.vigente`."""

    sede = models.ForeignKey('tenants.Sede', on_delete=models.PROTECT, related_name='tasas')
    tasa = models.DecimalField(max_digits=18, decimal_places=4, help_text='Bolívares por 1 USD.')
    fuente = models.CharField(max_length=50, help_text='Ej. BCV, paralelo, propia.')
    vigente_desde = models.DateTimeField(default=timezone.now)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='tasas_registradas',
        help_text='Quién la registró.',
    )

    class Meta:
        db_table = 'tasa_cambio'
        verbose_name = 'tasa de cambio'
        verbose_name_plural = 'tasas de cambio'
        ordering = ['-vigente_desde']
        indexes = [models.Index(fields=['sede', '-vigente_desde'], name='idx_tasa_sede_vigente')]
        constraints = [
            models.UniqueConstraint(
                fields=['sede', 'vigente_desde'],
                name='uq_tasa_sede_momento',
                violation_error_message='Ya hay una tasa para esa sede en ese momento.',
            ),
            models.CheckConstraint(condition=Q(tasa__gt=0), name='chk_tasa_positiva'),
        ]

    def __str__(self):
        return f'{self.tasa} Bs/USD ({self.fuente}) — {self.sede}'

    @classmethod
    def vigente(cls, sede, momento=None):
        momento = momento or timezone.now()
        return cls.objects.filter(sede=sede, vigente_desde__lte=momento).order_by('-vigente_desde').first()


class Caja(ModeloTenant):
    """Punto de cobro físico de una sede. Una sede puede tener varias."""

    sede = models.ForeignKey('tenants.Sede', on_delete=models.PROTECT, related_name='cajas')
    nombre = models.CharField(max_length=50, help_text='Ej. Caja 1.')
    activa = models.BooleanField(default=True)

    class Meta:
        db_table = 'caja'
        ordering = ['sede__nombre', 'nombre']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_caja_tenant_id'),
            models.UniqueConstraint(
                'sede',
                Lower('nombre'),
                name='uq_caja_nombre',
                violation_error_message='Esa sede ya tiene una caja con ese nombre.',
            ),
        ]

    def __str__(self):
        return f'{self.nombre} — {self.sede}'

    def clean(self):
        self.nombre = normalizar_texto(self.nombre)

    def save(self, *args, **kwargs):
        self.nombre = normalizar_texto(self.nombre)
        super().save(*args, **kwargs)

    def turno_abierto(self):
        return self.turnos.filter(estado=TurnoCaja.Estado.ABIERTO).first()


class TurnoCaja(ModeloTenant):
    """Un turno de un cajero en una caja, desde que la abre hasta que la
    cierra. Una caja tiene como máximo un turno abierto, y un cajero también.
    El desglose por método de pago y moneda está en `TurnoCajaDetalle`."""

    class Estado(models.TextChoices):
        ABIERTO = 'abierto', 'Abierto'
        CERRADO = 'cerrado', 'Cerrado'

    caja = models.ForeignKey(Caja, on_delete=models.PROTECT, related_name='turnos')
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='turnos_caja'
    )
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ABIERTO)
    fecha_apertura = models.DateTimeField(default=timezone.now)
    fecha_cierre = models.DateTimeField(null=True, blank=True)
    observaciones = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'turno_caja'
        verbose_name = 'turno de caja'
        verbose_name_plural = 'turnos de caja'
        ordering = ['-fecha_apertura']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_turno_tenant_id'),
            models.UniqueConstraint(
                fields=['caja'],
                condition=Q(estado='abierto'),
                name='uq_turno_abierto_por_caja',
                violation_error_message='Esa caja ya tiene un turno abierto.',
            ),
            models.UniqueConstraint(
                fields=['usuario'],
                condition=Q(estado='abierto'),
                name='uq_turno_abierto_por_usuario',
                violation_error_message='Ese cajero ya tiene un turno abierto en otra caja.',
            ),
            # Cerrado <=> tiene fecha de cierre.
            models.CheckConstraint(
                condition=Q(estado='abierto', fecha_cierre__isnull=True)
                | Q(estado='cerrado', fecha_cierre__isnull=False),
                name='chk_turno_cierre',
            ),
        ]

    def __str__(self):
        return f'{self.caja} — {self.usuario.nombre} ({self.get_estado_display()})'

    @property
    def sede(self):
        return self.caja.sede


class TurnoCajaDetalle(ModeloTenant):
    """Cuadre de un turno por método de pago y moneda: con cuánto abrió
    (fondo de caja), cuánto debería haber según el sistema y cuánto se contó."""

    turno = models.ForeignKey(TurnoCaja, on_delete=models.CASCADE, related_name='detalles')
    metodo_pago = models.CharField(max_length=20, choices=MetodoPago.choices)
    moneda = models.CharField(max_length=3, choices=Moneda.choices)
    monto_apertura = models.DecimalField(
        max_digits=14, decimal_places=2, default=0, help_text='Fondo con el que abrió (efectivo).'
    )
    monto_esperado = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True, help_text='Calculado al cerrar.'
    )
    monto_contado = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True, help_text='Conteo físico o bancario.'
    )

    class Meta:
        db_table = 'turno_caja_detalle'
        verbose_name = 'detalle de turno'
        verbose_name_plural = 'detalles de turno'
        constraints = [
            models.UniqueConstraint(
                fields=['turno', 'metodo_pago', 'moneda'],
                name='uq_turno_detalle',
                violation_error_message='Ese turno ya tiene una línea para ese método y moneda.',
            ),
            models.CheckConstraint(
                condition=Q(monto_apertura__gte=0), name='chk_turno_detalle_apertura'
            ),
        ]

    def __str__(self):
        return f'{self.get_metodo_pago_display()} {self.moneda}'

    @property
    def diferencia(self):
        """Contado menos esperado: negativo = falta dinero, positivo = sobra."""
        if self.monto_contado is None or self.monto_esperado is None:
            return None
        return self.monto_contado - self.monto_esperado

    def clean(self):
        if self.monto_apertura and self.metodo_pago != MetodoPago.EFECTIVO:
            raise ValidationError(
                {'monto_apertura': 'Solo el efectivo tiene fondo de apertura.'}
            )
