from django.contrib import admin

from tenants.admin import TenantAdminMixin, TenantInlineMixin

from .models import Caja, TasaCambio, TurnoCaja, TurnoCajaDetalle


@admin.register(TasaCambio)
class TasaCambioAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['sede', 'tasa', 'fuente', 'vigente_desde', 'usuario']
    list_filter = ['sede', 'fuente']
    date_hierarchy = 'vigente_desde'


@admin.register(Caja)
class CajaAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['nombre', 'sede', 'activa']
    list_filter = ['sede', 'activa']


class TurnoCajaDetalleInline(TenantInlineMixin, admin.TabularInline):
    model = TurnoCajaDetalle
    fields = ['metodo_pago', 'moneda', 'monto_apertura', 'monto_esperado', 'monto_contado', 'diferencia']
    readonly_fields = ['diferencia']
    extra = 0


@admin.register(TurnoCaja)
class TurnoCajaAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['caja', 'usuario', 'estado', 'fecha_apertura', 'fecha_cierre']
    list_filter = ['estado', 'caja__sede']
    inlines = [TurnoCajaDetalleInline]
