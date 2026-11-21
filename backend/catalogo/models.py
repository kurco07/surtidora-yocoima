from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower
from django.utils import timezone

from tenants.models import ModeloTenant, ModeloUUID, Moneda, Sede, TenantManager, normalizar_texto


class TipoVenta(models.TextChoices):
    UNIDAD = 'unidad', 'Por unidad'
    FRACCIONADO = 'fraccionado', 'Fraccionado (peso/volumen)'


class UnidadMedida(models.TextChoices):
    UNIDAD = 'unidad', 'Unidad'
    KG = 'kg', 'Kilogramo'
    G = 'g', 'Gramo'
    L = 'l', 'Litro'
    ML = 'ml', 'Mililitro'


# Magnitud de cada unidad: el contenido de una presentación debe medirse
# en la misma magnitud que su producto base (g con kg, ml con l).
MAGNITUD = {
    UnidadMedida.UNIDAD: 'cantidad',
    UnidadMedida.KG: 'masa',
    UnidadMedida.G: 'masa',
    UnidadMedida.L: 'volumen',
    UnidadMedida.ML: 'volumen',
}


class TipoCliente(ModeloUUID):
    """Igual para todas las empresas. Se siembra por migración
    (0002_tipos_cliente_iniciales)."""

    DETAL = 'Detal'
    MAYORISTA = 'Mayorista'

    nombre = models.CharField(max_length=30, unique=True)

    class Meta:
        db_table = 'tipo_cliente'
        verbose_name = 'tipo de cliente'
        verbose_name_plural = 'tipos de cliente'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class CategoriaProducto(ModeloTenant):
    """Categoría o subcategoría, en dos niveles como máximo:
    'Empaques' (sin padre) › 'Cajas para tortas' (padre = Empaques)."""

    categoria_padre = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='subcategorias',
        help_text='Vacío si es una categoría principal.',
    )
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'categoria_producto'
        verbose_name = 'categoría de producto'
        verbose_name_plural = 'categorías de producto'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_categoria_tenant_id'),
            # Sin distinguir mayúsculas: 'Empaques' y 'EMPAQUES' son la misma.
            # Dos subcategorías pueden llamarse igual si tienen distinto padre
            # (ej. 'Accesorios'); nulls_distinct=False hace que las categorías
            # principales (padre vacío) tampoco se repitan entre sí.
            models.UniqueConstraint(
                'tenant',
                'categoria_padre',
                Lower('nombre'),
                name='uq_categoria_nombre',
                nulls_distinct=False,
                violation_error_message='Ya existe una categoría con ese nombre en ese nivel.',
            ),
            models.CheckConstraint(
                condition=Q(categoria_padre__isnull=True) | ~Q(categoria_padre=F('id')),
                name='chk_categoria_padre_distinto',
            ),
        ]

    def __str__(self):
        if self.categoria_padre_id:
            return f'{self.categoria_padre.nombre} › {self.nombre}'
        return self.nombre

    # Se normaliza en clean() (antes de validar que no se repita) y en save()
    # (por si se guarda desde código sin pasar por la validación).
    def clean(self):
        self.nombre = normalizar_texto(self.nombre)
        padre = self.categoria_padre
        if padre is None:
            return
        if padre.categoria_padre_id is not None:
            raise ValidationError(
                {'categoria_padre': 'Solo hay dos niveles: el padre debe ser una categoría principal.'}
            )
        if self.pk is not None and self.subcategorias.exists():
            raise ValidationError(
                {'categoria_padre': 'Esta categoría tiene subcategorías; no puede volverse subcategoría.'}
            )

    def save(self, *args, **kwargs):
        self.nombre = normalizar_texto(self.nombre)
        super().save(*args, **kwargs)


class Marca(ModeloTenant):
    nombre = models.CharField(max_length=100)

    class Meta:
        db_table = 'marca'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_marca_tenant_id'),
            models.UniqueConstraint(
                'tenant',
                Lower('nombre'),
                name='uq_marca_nombre',
                violation_error_message='Ya existe una marca con ese nombre.',
            ),
        ]

    def __str__(self):
        return self.nombre

    def clean(self):
        self.nombre = normalizar_texto(self.nombre)

    def save(self, *args, **kwargs):
        self.nombre = normalizar_texto(self.nombre)
        super().save(*args, **kwargs)


class ProductoQuerySet(models.QuerySet):
    def de_categoria(self, categoria):
        """Productos de una categoría, incluidos los de sus subcategorías
        (filtrar por 'Empaques' también trae los de 'Empaques › Cajas')."""
        return self.filter(Q(categoria=categoria) | Q(categoria__categoria_padre=categoria))

    def disponibles_en(self, sede):
        """Productos que maneja una sede (asignados y marcados disponibles)."""
        return self.filter(en_sedes__sede=sede, en_sedes__disponible=True, activo=True)


class Producto(ModeloTenant):
    """Producto del catálogo de una empresa (el stock va por sede, en los lotes).

    Una presentación armada a partir de otro producto (ej. 'AFRECHO 500 G',
    que sale de 'AFRECHO' a granel) es su propio producto por unidad, con
    `producto_base` apuntando al granel y su contenido en
    `contenido_neto` + `unidad_contenido`. El contenido también sirve sin
    producto base para describir envases: 'LATA 397 G' -> 397 g,
    'DOCENA' -> 12 unidad, 'MILLAR' -> 1000 unidad."""

    categoria = models.ForeignKey(
        CategoriaProducto, on_delete=models.PROTECT, related_name='productos'
    )
    # Nullable: los insumos a granel genéricos (ej. AFRECHO) no tienen marca.
    marca = models.ForeignKey(
        Marca, on_delete=models.PROTECT, null=True, blank=True, related_name='productos'
    )
    nombre = models.CharField(max_length=150)
    descripcion = models.TextField(null=True, blank=True)
    tipo_venta = models.CharField(max_length=20, choices=TipoVenta.choices)
    unidad_medida = models.CharField(max_length=10, choices=UnidadMedida.choices)
    producto_base = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='presentaciones',
        help_text='Producto a granel del que sale esta presentación (ej. AFRECHO para AFRECHO 500 G).',
    )
    contenido_neto = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        null=True,
        blank=True,
        help_text='Cuánto trae cada unidad (ej. 500 para una bolsa de 500 g).',
    )
    unidad_contenido = models.CharField(
        max_length=10, choices=UnidadMedida.choices, null=True, blank=True
    )
    codigo_barras = models.CharField(max_length=60, null=True, blank=True)
    imagen_url = models.URLField(max_length=500, null=True, blank=True)
    # En la misma unidad que `unidad_medida` (kg, g, l, ml o unidades enteras).
    stock_minimo = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    activo = models.BooleanField(default=True)

    objects = TenantManager.from_queryset(ProductoQuerySet)()

    class Meta:
        db_table = 'producto'
        ordering = ['nombre']
        indexes = [
            # Catálogo web: listar los productos activos de una categoría.
            models.Index(fields=['categoria', 'activo'], name='idx_producto_categoria_activo'),
        ]
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_producto_tenant_id'),
            models.UniqueConstraint(
                'tenant',
                Lower('nombre'),
                name='uq_producto_nombre',
                violation_error_message='Ya existe un producto con ese nombre.',
            ),
            models.UniqueConstraint(
                fields=['tenant', 'codigo_barras'],
                name='uq_producto_codigo_barras',
                violation_error_message='Ya existe un producto con ese código de barras.',
            ),
            # Contenido y su unidad van juntos, y el contenido es positivo.
            models.CheckConstraint(
                condition=Q(contenido_neto__isnull=True, unidad_contenido__isnull=True)
                | Q(
                    contenido_neto__gt=0,
                    # isnull=False explícito: en un CHECK, `NULL IN (...)` no
                    # da falso sino NULL, y PostgreSQL lo dejaría pasar.
                    unidad_contenido__isnull=False,
                    unidad_contenido__in=UnidadMedida.values,
                ),
                name='chk_producto_contenido',
            ),
            # Una presentación se vende por unidad y siempre declara su contenido.
            models.CheckConstraint(
                condition=Q(producto_base__isnull=True)
                | Q(tipo_venta=TipoVenta.UNIDAD, contenido_neto__isnull=False),
                name='chk_producto_presentacion',
            ),
            models.CheckConstraint(
                condition=Q(producto_base__isnull=True) | ~Q(producto_base=F('id')),
                name='chk_producto_base_distinto',
            ),
            # Un producto por unidad se mide en 'unidad', y uno fraccionado nunca.
            models.CheckConstraint(
                condition=Q(tipo_venta=TipoVenta.UNIDAD, unidad_medida=UnidadMedida.UNIDAD)
                | Q(
                    tipo_venta=TipoVenta.FRACCIONADO,
                    unidad_medida__in=[
                        UnidadMedida.KG,
                        UnidadMedida.G,
                        UnidadMedida.L,
                        UnidadMedida.ML,
                    ],
                ),
                name='chk_producto_tipo_unidad',
            ),
            models.CheckConstraint(
                condition=Q(stock_minimo__gte=0), name='chk_producto_stock_minimo'
            ),
        ]

    def __str__(self):
        return self.nombre

    def clean(self):
        self.nombre = normalizar_texto(self.nombre)
        self.codigo_barras = normalizar_texto(self.codigo_barras) or None
        # Reglas que la base de datos no puede comprobar sola porque
        # dependen de otra fila (el producto base).
        base = self.producto_base
        if base is None:
            return
        if base.pk is not None and base.pk == self.pk:
            raise ValidationError({'producto_base': 'Un producto no puede ser su propia base.'})
        if base.producto_base_id is not None:
            raise ValidationError(
                {'producto_base': 'La base debe ser un producto a granel, no otra presentación.'}
            )
        if self.unidad_contenido and MAGNITUD[self.unidad_contenido] != MAGNITUD[base.unidad_medida]:
            raise ValidationError(
                {
                    'unidad_contenido': (
                        f'La base se mide en {base.unidad_medida}; el contenido debe '
                        'medirse en la misma magnitud (g/kg, ml/l o unidad).'
                    )
                }
            )

    def save(self, *args, **kwargs):
        self.nombre = normalizar_texto(self.nombre)
        self.codigo_barras = normalizar_texto(self.codigo_barras) or None
        super().save(*args, **kwargs)

    def precio_vigente(self, tipo_cliente, sede, momento=None):
        """Precio que se cobra hoy (o en `momento`) en una sede: el propio de
        esa sede si existe; si no, el general de la empresa."""
        momento = momento or timezone.now()
        vigentes = self.precios.filter(tipo_cliente=tipo_cliente, vigente_desde__lte=momento)
        return (
            vigentes.filter(sede=sede).order_by('-vigente_desde').first()
            or vigentes.filter(sede__isnull=True).order_by('-vigente_desde').first()
        )


class ProductoSede(ModeloTenant):
    """Qué productos maneja cada sede. El catálogo se define una vez por
    empresa y aquí se elige qué parte vende cada tienda."""

    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='en_sedes')
    sede = models.ForeignKey(Sede, on_delete=models.CASCADE, related_name='productos')
    disponible = models.BooleanField(
        default=True, help_text='Desmarcar para dejar de venderlo en esta sede sin perder el historial.'
    )
    # Vacío = usa el stock mínimo general del producto.
    stock_minimo = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        null=True,
        blank=True,
        help_text='Solo si esta sede necesita otro mínimo que el general del producto.',
    )

    class Meta:
        db_table = 'producto_sede'
        verbose_name = 'producto en sede'
        verbose_name_plural = 'productos en sede'
        constraints = [
            models.UniqueConstraint(
                fields=['producto', 'sede'],
                name='uq_producto_sede',
                violation_error_message='Ese producto ya está asignado a esa sede.',
            ),
            models.CheckConstraint(
                condition=Q(stock_minimo__isnull=True) | Q(stock_minimo__gte=0),
                name='chk_producto_sede_stock_minimo',
            ),
        ]

    def __str__(self):
        return f'{self.producto} en {self.sede}'

    @property
    def stock_minimo_efectivo(self):
        return self.producto.stock_minimo if self.stock_minimo is None else self.stock_minimo


class PrecioProducto(ModeloTenant):
    """Precio por tipo de cliente, general o de una sede.

    - Sin sede: precio general de la empresa, vale en todas las sedes.
    - Con sede: reemplaza al general solo en esa sede.
    Para cambiar un precio se crea una fila nueva con otro `vigente_desde`,
    así queda el historial. Ver `Producto.precio_vigente`."""

    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name='precios')
    tipo_cliente = models.ForeignKey(TipoCliente, on_delete=models.PROTECT, related_name='precios')
    sede = models.ForeignKey(
        Sede,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='precios',
        help_text='Vacío = precio general para todas las sedes.',
    )
    precio = models.DecimalField(max_digits=14, decimal_places=2)
    moneda = models.CharField(max_length=3, choices=Moneda.choices)
    vigente_desde = models.DateTimeField()

    class Meta:
        db_table = 'precio_producto'
        verbose_name = 'precio de producto'
        verbose_name_plural = 'precios de producto'
        constraints = [
            models.UniqueConstraint(
                fields=['producto', 'tipo_cliente', 'sede', 'vigente_desde'],
                name='uq_precio_producto',
                nulls_distinct=False,
                violation_error_message='Ya hay un precio para ese producto, tipo de cliente, '
                'sede y fecha.',
            ),
            models.CheckConstraint(condition=Q(precio__gte=0), name='chk_precio_no_negativo'),
            models.CheckConstraint(
                condition=Q(moneda__in=Moneda.values), name='chk_precio_moneda'
            ),
        ]

    def __str__(self):
        donde = self.sede or 'todas las sedes'
        return f'{self.producto} — {self.tipo_cliente} ({donde}): {self.precio} {self.moneda}'
