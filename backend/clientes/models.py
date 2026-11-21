from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from tenants.models import ModeloTenant, normalizar_texto


class Cliente(ModeloTenant):
    """Cliente registrado de una empresa (repostero frecuente o casual).

    Las ventas de mostrador pueden hacerse sin cliente. El e-commerce y los
    precios de mayorista sí necesitan un cliente registrado. Con contraseña
    (`password`, cifrada) el cliente tiene cuenta en la tienda online; los
    registrados solo en caja no la tienen.

    Su sesión en la tienda es independiente de la del personal: no son
    usuarios de Django (no entran al panel ni al POS)."""

    tipo_cliente = models.ForeignKey(
        'catalogo.TipoCliente',
        on_delete=models.PROTECT,
        related_name='clientes',
        help_text='Define qué lista de precios le corresponde.',
    )
    nombre = models.CharField(max_length=150, help_text='Nombre o razón social.')
    documento = models.CharField(
        max_length=20, null=True, blank=True, help_text='Cédula o RIF, ej. V-12345678 o J-40123456-7.'
    )
    email = models.EmailField(max_length=150, null=True, blank=True)
    telefono = models.CharField(
        max_length=30, null=True, blank=True, help_text='También se usa para WhatsApp.'
    )
    activo = models.BooleanField(default=True)
    # Cifrada como la del personal (PBKDF2). Vacía = sin cuenta en la tienda.
    password = models.CharField(max_length=128, null=True, blank=True)
    fecha_registro = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'cliente'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_cliente_tenant_id'),
            models.UniqueConstraint(
                fields=['tenant', 'documento'],
                condition=Q(documento__isnull=False),
                name='uq_cliente_documento',
                violation_error_message='Ya existe un cliente con ese documento.',
            ),
            models.UniqueConstraint(
                'tenant',
                Lower('email'),
                condition=Q(email__isnull=False),
                name='uq_cliente_email',
                violation_error_message='Ya existe un cliente con ese email.',
            ),
        ]

    def __str__(self):
        return f'{self.nombre} ({self.documento})' if self.documento else self.nombre

    def clean(self):
        self.nombre = normalizar_texto(self.nombre)
        # 'v-12.345.678' -> 'V-12345678': el mismo documento se escribe igual siempre.
        if self.documento:
            self.documento = self.documento.upper().replace('.', '').replace(' ', '')
        self.email = self.email.lower() if self.email else None

    @property
    def tiene_cuenta(self):
        return bool(self.password)

    def set_password(self, clave):
        self.password = make_password(clave)

    def check_password(self, clave):
        return self.tiene_cuenta and check_password(clave, self.password)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class DireccionCliente(ModeloTenant):
    """Direcciones guardadas de un cliente para el delivery (casa, negocio…)."""

    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name='direcciones')
    alias = models.CharField(max_length=40, null=True, blank=True, help_text='Ej. Casa, Negocio.')
    direccion = models.TextField()
    referencia = models.CharField(max_length=200, null=True, blank=True, help_text='Punto de referencia.')
    # Para la ruta del repartidor (Fase 5); opcionales por ahora.
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    es_principal = models.BooleanField(default=False)

    class Meta:
        db_table = 'direccion_cliente'
        verbose_name = 'dirección de cliente'
        verbose_name_plural = 'direcciones de clientes'
        ordering = ['-es_principal', 'alias']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_direccion_cliente_tenant_id'),
            models.UniqueConstraint(
                fields=['cliente'], condition=Q(es_principal=True), name='uq_direccion_cliente_principal'
            ),
        ]

    def __str__(self):
        return f'{self.alias or "Dirección"}: {self.direccion}'
