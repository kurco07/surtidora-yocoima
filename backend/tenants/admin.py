from django.contrib import admin
from django.forms.models import BaseInlineFormSet

from .models import ConfiguracionTienda, PersonalizacionMarca, Sede, Suscripcion, Tenant


def es_plataforma(request):
    return request.user.is_authenticated and request.user.tenant_id is None


class TenantAdminMixin:
    """Admin de un modelo con empresa.

    - Personal de una empresa: no ve el campo `tenant`; se asigna solo.
    - Plataforma: ve la columna y el filtro de empresa, y la elige al crear.
    """

    def get_exclude(self, request, obj=None):
        exclude = list(super().get_exclude(request, obj) or [])
        if not es_plataforma(request):
            exclude.append('tenant')
        return exclude

    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if self.fieldsets and es_plataforma(request):
            return [('Empresa', {'fields': ['tenant']}), *fieldsets]
        return fieldsets

    def get_list_display(self, request):
        columnas = list(super().get_list_display(request))
        return [*columnas, 'tenant'] if es_plataforma(request) else columnas

    def get_list_filter(self, request):
        filtros = list(super().get_list_filter(request))
        return ['tenant', *filtros] if es_plataforma(request) else filtros


class TenantInlineFormSet(BaseInlineFormSet):
    def _construct_form(self, i, **kwargs):
        form = super()._construct_form(i, **kwargs)
        # Las filas hijas son de la misma empresa que el registro padre.
        if form.instance.tenant_id is None:
            form.instance.tenant_id = self.instance.tenant_id
        return form


class TenantInlineMixin:
    formset = TenantInlineFormSet
    exclude = ['tenant']


class SoloPlataformaMixin:
    """Solo el superusuario de la plataforma administra esto."""

    def has_module_permission(self, request):
        return es_plataforma(request) and super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        return es_plataforma(request) and super().has_view_permission(request, obj)

    def has_add_permission(self, request, *args):
        return es_plataforma(request) and super().has_add_permission(request, *args)

    def has_change_permission(self, request, obj=None):
        return es_plataforma(request) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return es_plataforma(request) and super().has_delete_permission(request, obj)


class CatalogoGlobalAdminMixin:
    """Catálogos iguales para todas las empresas (roles, tipos de cliente):
    el personal los ve pero solo la plataforma los modifica."""

    def has_add_permission(self, request, *args):
        return es_plataforma(request) and super().has_add_permission(request, *args)

    def has_change_permission(self, request, obj=None):
        return es_plataforma(request) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return es_plataforma(request) and super().has_delete_permission(request, obj)


class SedeInline(admin.TabularInline):
    model = Sede
    fk_name = 'tenant'
    fields = ['nombre', 'direccion', 'telefono', 'activa']
    extra = 0


class PersonalizacionInline(admin.StackedInline):
    model = PersonalizacionMarca
    fk_name = 'tenant'
    extra = 0


@admin.register(Tenant)
class TenantAdmin(SoloPlataformaMixin, admin.ModelAdmin):
    list_display = ['nombre', 'slug', 'estado', 'creado_en']
    list_filter = ['estado']
    search_fields = ['nombre', 'slug']
    prepopulated_fields = {'slug': ['nombre']}
    inlines = [SedeInline, PersonalizacionInline]


@admin.register(Sede)
class SedeAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['nombre', 'direccion', 'telefono', 'activa']
    list_filter = ['activa']
    search_fields = ['nombre']


@admin.register(PersonalizacionMarca)
class PersonalizacionMarcaAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['nombre_mostrado', 'color_primario', 'color_secundario']


@admin.register(ConfiguracionTienda)
class ConfiguracionTiendaAdmin(TenantAdminMixin, admin.ModelAdmin):
    list_display = ['tenant', 'delivery_activo', 'costo_delivery', 'efectivo_al_retirar']


@admin.register(Suscripcion)
class SuscripcionAdmin(SoloPlataformaMixin, TenantAdminMixin, admin.ModelAdmin):
    list_display = ['plan', 'precio_acordado', 'moneda', 'estado', 'proximo_cobro']
    list_filter = ['estado', 'plan']
