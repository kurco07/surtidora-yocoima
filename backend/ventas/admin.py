from django.contrib import admin

from tenants.admin import TenantAdminMixin, TenantInlineMixin

from .models import DetalleVenta, Pago, Venta


class DetalleVentaInline(TenantInlineMixin, admin.TabularInline):
    model = DetalleVenta
    fields = ['producto', 'lote', 'cantidad', 'precio_unitario', 'subtotal']
    readonly_fields = ['subtotal']
    autocomplete_fields = ['producto']
    extra = 0


class PagoInline(TenantInlineMixin, admin.TabularInline):
    model = Pago
    fields = [
        'tipo',
        'metodo_pago',
        'moneda',
        'monto',
        'tasa_cambio_aplicada',
        'monto_usd',
        'referencia',
        'validado',
    ]
    readonly_fields = ['monto_usd']
    extra = 0


@admin.register(Venta)
class VentaAdmin(TenantAdminMixin, admin.ModelAdmin):
    """Las ventas se registran desde el POS (ventas.servicios), que descuenta
    el stock y valida los pagos. Aquí se consultan y, si hace falta, se
    corrigen datos puntuales."""

    list_display = ['numero', 'sede', 'fecha', 'canal', 'estado', 'cliente', 'tipo_cliente', 'total', 'usuario']
    list_filter = ['sede', 'canal', 'estado', 'tipo_cliente']
    search_fields = ['numero', 'cliente__nombre', 'cliente__documento']
    readonly_fields = ['numero', 'subtotal', 'total']
    date_hierarchy = 'fecha'
    inlines = [DetalleVentaInline, PagoInline]
