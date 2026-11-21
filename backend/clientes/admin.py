from django.contrib import admin

from tenants.admin import TenantAdminMixin

from .models import Cliente


@admin.register(Cliente)
class ClienteAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['nombre', 'documento', 'tipo_cliente', 'telefono', 'email', 'activo']
    list_filter = ['tipo_cliente', 'activo']
    search_fields = ['nombre', 'documento', 'email', 'telefono']
