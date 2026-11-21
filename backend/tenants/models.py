import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from . import contexto


class Moneda(models.TextChoices):
    USD = 'USD', 'Dólar (USD)'
    VES = 'VES', 'Bolívar (VES)'


def normalizar_texto(valor):
    """Quita espacios al inicio/final y deja uno solo entre palabras:
    '  AJONJOLI   BLANCO ' -> 'AJONJOLI BLANCO'."""
    return ' '.join(valor.split()) if valor else valor


class ModeloUUID(models.Model):
    """Base de todos los modelos: id UUID v7 (ordenado por fecha, se puede
    generar sin conexión y no revela cuántos registros hay)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)

    class Meta:
        abstract = True


class TenantManager(models.Manager):
    """Filtra solo por la empresa activa (ver tenants/contexto.py)."""

    def get_queryset(self):
        queryset = super().get_queryset()
        tenant_id, plataforma = contexto.estado()
        if tenant_id:
            return queryset.filter(tenant_id=tenant_id)
        if plataforma:
            return queryset
        return queryset.none()


class ModeloTenant(ModeloUUID):
    """Base de todo lo que pertenece a una empresa.

    Cada modelo que herede de aquí debe:
    - declarar `UniqueConstraint(fields=['tenant', 'id'])` si otras tablas le
      apuntan (lo usan las claves foráneas compuestas);
    - agregarse a la lista de tenants/aislamiento.py para tener RLS.
    """

    tenant = models.ForeignKey(
        'tenants.Tenant',
        on_delete=models.PROTECT,
        default=contexto.tenant_id_actual,
        related_name='+',
        verbose_name='empresa',
    )

    objects = TenantManager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.tenant_id is None:
            self.tenant_id = contexto.tenant_id_actual()
        super().save(*args, **kwargs)

    def validate_constraints(self, exclude=None):
        # Las restricciones únicas incluyen `tenant` ('Empaques' no se repite
        # dentro de una empresa). Si un formulario no muestra ese campo,
        # Django se saltaría esas validaciones y fallaría recién al guardar.
        if exclude:
            exclude = set(exclude) - {'tenant'}
        validar_mismo_tenant(self)
        super().validate_constraints(exclude=exclude)


def validar_mismo_tenant(instancia):
    """Da un error claro en el formulario si una relación apunta a un registro
    de otra empresa. La base de datos también lo impide (claves foráneas
    compuestas), pero ahí solo daría un error genérico al guardar."""
    errores = {}
    for campo in instancia._meta.concrete_fields:
        if not campo.is_relation or campo.name == 'tenant':
            continue
        modelo = campo.related_model
        if not any(f.name == 'tenant' for f in modelo._meta.concrete_fields):
            continue
        relacionado_id = getattr(instancia, campo.attname)
        if relacionado_id is None:
            continue
        tenant_relacionado = (
            modelo._base_manager.filter(pk=relacionado_id).values_list('tenant_id', flat=True).first()
        )
        if tenant_relacionado is not None and tenant_relacionado != instancia.tenant_id:
            errores[campo.name] = 'Pertenece a otra empresa.'
    if errores:
        raise ValidationError(errores)


class Tenant(ModeloUUID):
    """Una empresa cliente de la plataforma (ej. Surtidora Yocoima)."""

    class Estado(models.TextChoices):
        ACTIVO = 'activo', 'Activo'
        SUSPENDIDO = 'suspendido', 'Suspendido'

    nombre = models.CharField(max_length=150)
    slug = models.SlugField(
        max_length=60, unique=True, help_text='Identificador para la URL, ej. surtidora-yocoima.'
    )
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.ACTIVO)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'tenant'
        verbose_name = 'empresa'
        verbose_name_plural = 'empresas'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Sede(ModeloTenant):
    """Tienda física de una empresa. El catálogo es de la empresa; el stock,
    los lotes y la caja son de cada sede."""

    nombre = models.CharField(max_length=100)
    direccion = models.TextField(null=True, blank=True)
    telefono = models.CharField(max_length=30, null=True, blank=True)
    zona_horaria = models.CharField(max_length=50, default='America/Caracas')
    activa = models.BooleanField(default=True)

    class Meta:
        db_table = 'sede'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_sede_tenant_id'),
            models.UniqueConstraint(
                'tenant',
                Lower('nombre'),
                name='uq_sede_nombre',
                violation_error_message='Ya existe una sede con ese nombre.',
            ),
        ]

    def __str__(self):
        return self.nombre

    def clean(self):
        self.nombre = normalizar_texto(self.nombre)

    def save(self, *args, **kwargs):
        self.nombre = normalizar_texto(self.nombre)
        super().save(*args, **kwargs)


class PersonalizacionMarca(ModeloTenant):
    """Identidad visual de cada empresa: la misma plataforma se ve con el
    logo, colores y nombre de cada tienda."""

    tenant = models.OneToOneField(
        Tenant,
        on_delete=models.PROTECT,
        default=contexto.tenant_id_actual,
        related_name='personalizacion',
        verbose_name='empresa',
    )
    nombre_mostrado = models.CharField(max_length=150)
    logo_url = models.URLField(max_length=500, null=True, blank=True)
    color_primario = models.CharField(max_length=7, null=True, blank=True, help_text='Ej. #D35400')
    color_secundario = models.CharField(max_length=7, null=True, blank=True)

    class Meta:
        db_table = 'personalizacion_marca'
        verbose_name = 'personalización de marca'
        verbose_name_plural = 'personalización de marca'
        constraints = [
            models.CheckConstraint(
                condition=Q(color_primario__isnull=True)
                | Q(color_primario__regex=r'^#[0-9A-Fa-f]{6}$'),
                name='chk_personalizacion_color_primario',
                violation_error_message='El color debe tener el formato #RRGGBB.',
            ),
            models.CheckConstraint(
                condition=Q(color_secundario__isnull=True)
                | Q(color_secundario__regex=r'^#[0-9A-Fa-f]{6}$'),
                name='chk_personalizacion_color_secundario',
                violation_error_message='El color debe tener el formato #RRGGBB.',
            ),
        ]

    def __str__(self):
        return self.nombre_mostrado


class Suscripcion(ModeloTenant):
    """Plan que paga cada empresa por usar la plataforma. Se guarda el
    historial; solo puede haber una activa por empresa."""

    class Estado(models.TextChoices):
        ACTIVA = 'activa', 'Activa'
        PAUSADA = 'pausada', 'Pausada'
        CANCELADA = 'cancelada', 'Cancelada'

    plan = models.CharField(max_length=50)
    precio_acordado = models.DecimalField(max_digits=10, decimal_places=2)
    moneda = models.CharField(max_length=3, choices=Moneda.choices, default=Moneda.USD)
    proveedor_de_pago = models.CharField(max_length=50)
    referencia_externa = models.CharField(max_length=100, null=True, blank=True)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.ACTIVA)
    proximo_cobro = models.DateField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'suscripcion'
        verbose_name = 'suscripción'
        verbose_name_plural = 'suscripciones'
        constraints = [
            models.UniqueConstraint(
                fields=['tenant'],
                condition=Q(estado='activa'),
                name='uq_suscripcion_una_activa',
                violation_error_message='Esta empresa ya tiene una suscripción activa.',
            ),
            models.CheckConstraint(
                condition=Q(precio_acordado__gte=0), name='chk_suscripcion_precio'
            ),
        ]

    def __str__(self):
        return f'{self.plan} ({self.get_estado_display()})'


class ConfiguracionTienda(ModeloTenant):
    """Configuración de cada empresa (pantalla Configuración del panel):
    datos del negocio, cómo cobra y entrega la tienda online (HU16) y quién
    atiende los pedidos online. Un método de pago con sus datos vacíos no se
    ofrece al cliente."""

    tenant = models.OneToOneField(
        Tenant,
        on_delete=models.PROTECT,
        default=contexto.tenant_id_actual,
        related_name='configuracion_tienda',
        verbose_name='empresa',
    )
    delivery_activo = models.BooleanField(default=True)
    costo_delivery = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text='En USD.')
    efectivo_al_retirar = models.BooleanField(
        default=True, help_text='Permite pagar en efectivo en la caja al retirar el pedido.'
    )
    pago_movil = models.TextField(null=True, blank=True, help_text='Teléfono, banco, cédula/RIF y titular.')
    transferencia = models.TextField(null=True, blank=True, help_text='Banco, número de cuenta, RIF y titular.')
    zelle = models.TextField(null=True, blank=True, help_text='Correo y titular de la cuenta Zelle.')

    # Quién atiende los pedidos online. El gerente y el administrador siempre pueden.
    cajero_aprueba_pedidos = models.BooleanField(
        default=False, help_text='El cajero también aprueba y entrega pedidos online, desde el POS.'
    )
    despacho_activo = models.BooleanField(
        default=True,
        help_text='Área de despacho: rol Encargado de Despacho y flujo completo '
        '(en empaque, en camino). Desactivada: aprobado → listo → entregado.',
    )

    # Datos del negocio (tienda online y recibos).
    rif = models.CharField(max_length=20, null=True, blank=True)
    telefono = models.CharField(max_length=30, null=True, blank=True)
    direccion = models.TextField(null=True, blank=True)
    horario = models.CharField(max_length=120, null=True, blank=True, help_text='Ej. Lun–Sáb, 8:00 a.m. – 6:00 p.m.')

    class Meta:
        db_table = 'configuracion_tienda'
        verbose_name = 'configuración de la tienda online'
        verbose_name_plural = 'configuración de la tienda online'
        constraints = [
            models.CheckConstraint(condition=Q(costo_delivery__gte=0), name='chk_configuracion_costo_delivery'),
        ]

    def __str__(self):
        return f'Tienda online de {self.tenant}'

    @classmethod
    def actual(cls):
        """La de la empresa activa; si aún no se configuró, una con los
        valores por defecto (sin guardar) y sin delivery, que no tiene costo."""
        return cls.objects.first() or cls(delivery_activo=False)

    def atiende_pedidos(self, nombre_rol):
        """¿Ese rol atiende la bandeja de pedidos online? Gerente y
        administrador siempre; el encargado solo con el área de despacho
        activada; el cajero solo si la tienda lo permite."""
        from usuarios.models import Rol

        if nombre_rol in (Rol.ADMINISTRADOR, Rol.GERENTE):
            return True
        if nombre_rol == Rol.ENCARGADO_DESPACHO:
            return self.despacho_activo
        if nombre_rol == Rol.CAJERO:
            return self.cajero_aprueba_pedidos
        return False
