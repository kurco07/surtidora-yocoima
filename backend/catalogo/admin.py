from django.contrib import admin

from tenants.admin import CatalogoGlobalAdminMixin, TenantAdminMixin, TenantInlineMixin

from .models import CategoriaProducto, Marca, PrecioProducto, Producto, ProductoSede, TipoCliente


@admin.register(TipoCliente)
class TipoClienteAdmin(CatalogoGlobalAdminMixin, admin.ModelAdmin):
    list_display = ['nombre']


class SubcategoriaInline(TenantInlineMixin, admin.TabularInline):
    model = CategoriaProducto
    fk_name = 'categoria_padre'
    fields = ['nombre', 'descripcion']
    extra = 1
    verbose_name = 'subcategoría'
    verbose_name_plural = 'subcategorías'


@admin.register(CategoriaProducto)
class CategoriaProductoAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['__str__', 'descripcion']
    list_filter = [('categoria_padre', admin.EmptyFieldListFilter)]
    search_fields = ['nombre', 'categoria_padre__nombre']
    autocomplete_fields = ['categoria_padre']
    inlines = [SubcategoriaInline]


@admin.register(Marca)
class MarcaAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['nombre']
    search_fields = ['nombre']


class ProductoSedeInline(TenantInlineMixin, admin.TabularInline):
    model = ProductoSede
    extra = 1
    verbose_name = 'sede que lo maneja'
    verbose_name_plural = 'sedes que lo manejan'


class PrecioProductoInline(TenantInlineMixin, admin.TabularInline):
    model = PrecioProducto
    fields = ['tipo_cliente', 'sede', 'precio', 'moneda', 'vigente_desde']
    extra = 1


@admin.register(Producto)
class ProductoAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = [
        'nombre',
        'marca',
        'categoria',
        'tipo_venta',
        'unidad_medida',
        'contenido',
        'producto_base',
        'activo',
    ]
    list_filter = ['categoria', 'marca', 'tipo_venta', 'activo']
    search_fields = ['nombre', 'codigo_barras', 'marca__nombre']
    autocomplete_fields = ['categoria', 'marca', 'producto_base']
    fieldsets = [
        (None, {'fields': ['nombre', 'categoria', 'marca', 'descripcion', 'activo']}),
        ('Venta', {'fields': ['tipo_venta', 'unidad_medida', 'stock_minimo', 'codigo_barras']}),
        (
            'Presentación',
            {
                'description': 'Solo si es una presentación armada (ej. bolsa de 500 g) '
                'o un envase con contenido fijo (lata 397 g, docena, millar).',
                'fields': ['producto_base', 'contenido_neto', 'unidad_contenido'],
            },
        ),
        ('Imagen', {'fields': ['imagen_url']}),
    ]
    inlines = [ProductoSedeInline, PrecioProductoInline]

    @admin.display(description='contenido')
    def contenido(self, obj):
        if obj.contenido_neto is None:
            return '—'
        return f'{obj.contenido_neto.normalize():f} {obj.unidad_contenido}'


@admin.register(PrecioProducto)
class PrecioProductoAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['producto', 'tipo_cliente', 'sede', 'precio', 'moneda', 'vigente_desde']
    list_filter = ['tipo_cliente', 'sede', 'moneda']
    autocomplete_fields = ['producto']
