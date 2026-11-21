from django.contrib import admin

from tenants.admin import TenantAdminMixin

from .models import Fraccionamiento, Lote, Merma, MovimientoInventario


@admin.register(Lote)
class LoteAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = [
        'producto',
        'numero_lote',
        'sede',
        'proveedor',
        'fecha_ingreso',
        'fecha_vencimiento',
        'cantidad_actual',
    ]
    list_filter = ['sede', 'proveedor']
    search_fields = ['numero_lote', 'producto__nombre']
    autocomplete_fields = ['producto', 'proveedor']
    ordering = ['fecha_vencimiento']


@admin.register(MovimientoInventario)
class MovimientoInventarioAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['fecha', 'tipo_movimiento', 'lote', 'cantidad', 'usuario']
    list_filter = ['tipo_movimiento', 'lote__sede']
    readonly_fields = ['fecha']


@admin.register(Merma)
class MermaAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['fecha', 'lote', 'cantidad', 'causa', 'usuario']
    list_filter = ['causa', 'lote__sede']
    readonly_fields = ['fecha']


@admin.register(Fraccionamiento)
class FraccionamientoAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['fecha', 'lote_origen', 'cantidad_origen_consumida', 'lote_resultante', 'cantidad_resultante_generada', 'usuario']
    list_filter = ['lote_origen__sede']
    readonly_fields = ['fecha']
