from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from tenants.admin import CatalogoGlobalAdminMixin, TenantAdminMixin, TenantInlineMixin

from .models import Rol, Usuario, UsuarioSede


class UsuarioCreationForm(AdminUserCreationForm):
    class Meta(AdminUserCreationForm.Meta):
        model = Usuario
        fields = ['email', 'nombre']


class UsuarioChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = Usuario
        fields = '__all__'


@admin.register(Rol)
class RolAdmin(CatalogoGlobalAdminMixin, admin.ModelAdmin):
    list_display = ['nombre', 'descripcion']


class UsuarioSedeInline(TenantInlineMixin, admin.TabularInline):
    model = UsuarioSede
    extra = 1
    verbose_name = 'sede donde trabaja'
    verbose_name_plural = 'sedes donde trabaja (no hace falta si tiene acceso a todas)'


@admin.register(Usuario)
class UsuarioAdmin(TenantAdminMixin, UserAdmin):
    form = UsuarioChangeForm
    add_form = UsuarioCreationForm
    ordering = ['email']
    list_display = ['email', 'nombre', 'rol', 'acceso_todas_sedes', 'is_active', 'is_staff']
    list_filter = ['rol', 'sedes', 'acceso_todas_sedes', 'is_active', 'is_staff']
    search_fields = ['email', 'nombre']
    readonly_fields = ['fecha_creacion', 'last_login']
    inlines = [UsuarioSedeInline]
    fieldsets = [
        (None, {'fields': ['email', 'password']}),
        ('Datos personales', {'fields': ['nombre', 'telefono']}),
        ('Puesto', {'fields': ['rol', 'acceso_todas_sedes']}),
        ('Estado y permisos', {'fields': ['is_active', 'is_staff', 'is_superuser']}),
        ('Fechas', {'fields': ['fecha_creacion', 'last_login']}),
    ]
    add_fieldsets = [
        (
            None,
            {
                'classes': ['wide'],
                'fields': [
                    'email',
                    'nombre',
                    'rol',
                    'acceso_todas_sedes',
                    'is_staff',
                    'password1',
                    'password2',
                ],
            },
        ),
    ]
