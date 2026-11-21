from django.contrib import admin

from tenants.admin import TenantAdminMixin

from .models import OrdenCompra, Proveedor


@admin.register(Proveedor)
class ProveedorAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['nombre', 'rif', 'telefono', 'email', 'activo']
    list_filter = ['activo']
    search_fields = ['nombre', 'rif']


@admin.register(OrdenCompra)
class OrdenCompraAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['codigo', 'proveedor', 'sede', 'estado', 'total', 'fecha']
    list_filter = ['estado', 'sede']
