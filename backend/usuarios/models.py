from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.db.models import Q

from tenants import contexto
from tenants.models import ModeloTenant, ModeloUUID, validar_mismo_tenant


class Rol(ModeloUUID):
    """Roles internos del personal, iguales para todas las empresas. Se
    siembran por migración (0002_roles_iniciales), no se crean desde la UI."""

    ADMINISTRADOR = 'Administrador'
    GERENTE = 'Gerente de sede'
    CAJERO = 'Cajero'
    ALMACENISTA = 'Almacenista'
    REPARTIDOR = 'Repartidor'
    ENCARGADO_DESPACHO = 'Encargado de Despacho'

    nombre = models.CharField(max_length=50, unique=True)
    descripcion = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'rol'
        verbose_name = 'rol'
        verbose_name_plural = 'roles'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


# Quién entra al panel de gestión y quién vende en el POS.
ROLES_PANEL = frozenset({Rol.ADMINISTRADOR, Rol.GERENTE})
ROLES_POS = frozenset({Rol.ADMINISTRADOR, Rol.GERENTE, Rol.CAJERO})
# Quién atiende la bandeja de pedidos online depende de la configuración de
# cada empresa: ver ConfiguracionTienda.atiende_pedidos.


class UsuarioManager(BaseUserManager):
    def get_queryset(self):
        # Un usuario de una empresa solo ve a los de su empresa. Sin empresa
        # activa (inicio de sesión, plataforma) no se filtra: el login tiene
        # que poder encontrar a cualquier usuario por su email.
        queryset = super().get_queryset()
        tenant_id = contexto.tenant_id_actual()
        return queryset.filter(tenant_id=tenant_id) if tenant_id else queryset

    def create_user(self, email, nombre, password=None, **extra):
        if not email:
            raise ValueError('El usuario debe tener un email')
        usuario = self.model(email=self.normalize_email(email), nombre=nombre, **extra)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, email, nombre, password=None, **extra):
        """Superusuario de la plataforma: sin empresa ni rol, ve todas las empresas."""
        extra.setdefault('is_staff', True)
        extra.setdefault('is_superuser', True)
        return self.create_user(email, nombre, password, **extra)


class Turno(models.TextChoices):
    """Horario de trabajo del empleado (no confundir con el turno de caja)."""

    MANANA = 'manana', 'Mañana'
    TARDE = 'tarde', 'Tarde'
    COMPLETO = 'completo', 'Completo'


class Usuario(AbstractBaseUser, PermissionsMixin, ModeloUUID):
    """Cuentas del personal interno (los clientes van en su propia tabla, Fase 2).

    - Con empresa: personal de una tienda, con `rol` obligatorio. Trabaja en
      las sedes de `sedes` (una o varias), o en todas si
      `acceso_todas_sedes` está marcado (ej. el dueño).
    - Sin empresa: superusuario de la plataforma, sin rol ni sedes.

    La contraseña se guarda cifrada en la columna `password`. Esta tabla no
    tiene RLS (como auth.users en Supabase) porque el login debe buscar
    usuarios antes de saber de qué empresa son; el aislamiento lo hace
    `UsuarioManager`. Por eso el email es único en toda la plataforma.
    """

    tenant = models.ForeignKey(
        'tenants.Tenant',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        default=contexto.tenant_id_actual,
        related_name='usuarios',
        verbose_name='empresa',
        help_text='Vacío solo para superusuarios de la plataforma.',
    )
    sedes = models.ManyToManyField(
        'tenants.Sede',
        through='UsuarioSede',
        related_name='usuarios',
        blank=True,
        help_text='Sedes en las que trabaja.',
    )
    acceso_todas_sedes = models.BooleanField(
        'acceso a todas las sedes',
        default=False,
        help_text='Para el dueño o administradores: trabaja en todas las sedes, '
        'incluidas las que se abran después.',
    )
    rol = models.ForeignKey(
        Rol, on_delete=models.PROTECT, null=True, blank=True, related_name='usuarios'
    )
    nombre = models.CharField(max_length=120)
    email = models.EmailField(max_length=150, unique=True)
    telefono = models.CharField(max_length=30, null=True, blank=True)
    turno = models.CharField(max_length=10, choices=Turno.choices, null=True, blank=True)
    fecha_ingreso = models.DateField('fecha de ingreso', null=True, blank=True)
    # `activo` del diccionario: permite desactivar sin borrar el historial.
    is_active = models.BooleanField('activo', default=True, db_column='activo')
    # Acceso al panel de administración de Django.
    is_staff = models.BooleanField('acceso al admin', default=False)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    objects = UsuarioManager()

    USERNAME_FIELD = 'email'
    EMAIL_FIELD = 'email'
    REQUIRED_FIELDS = ['nombre']

    class Meta:
        db_table = 'usuario'
        verbose_name = 'usuario'
        verbose_name_plural = 'usuarios'
        ordering = ['nombre']
        constraints = [
            models.UniqueConstraint(fields=['tenant', 'id'], name='uq_usuario_tenant_id'),
            # Personal de empresa: con rol. Plataforma: sin rol, y superusuario.
            models.CheckConstraint(
                condition=Q(tenant__isnull=False, rol__isnull=False)
                | Q(tenant__isnull=True, rol__isnull=True, is_superuser=True),
                name='chk_usuario_tenant_rol',
                violation_error_message=(
                    'El personal de una empresa necesita un rol; los usuarios sin '
                    'empresa solo pueden ser superusuarios de la plataforma, sin rol.'
                ),
            ),
        ]

    def __str__(self):
        return f'{self.nombre} <{self.email}>'

    @property
    def es_plataforma(self):
        return self.tenant_id is None

    def sedes_permitidas(self):
        """Sedes en las que puede operar este usuario."""
        from tenants.models import Sede

        if self.es_plataforma or self.acceso_todas_sedes:
            return Sede.objects.filter(tenant_id=self.tenant_id) if self.tenant_id else Sede.objects.all()
        return self.sedes.all()

    def validate_constraints(self, exclude=None):
        # Igual que ModeloTenant: validar las restricciones que incluyen
        # `tenant` aunque el formulario no muestre el campo.
        if exclude:
            exclude = set(exclude) - {'tenant'}
        validar_mismo_tenant(self)
        super().validate_constraints(exclude=exclude)


class UsuarioSede(ModeloTenant):
    """En qué sedes trabaja cada empleado (puede ser más de una)."""

    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='asignaciones_sede')
    sede = models.ForeignKey('tenants.Sede', on_delete=models.CASCADE, related_name='asignaciones_usuario')

    class Meta:
        db_table = 'usuario_sede'
        verbose_name = 'sede del usuario'
        verbose_name_plural = 'sedes del usuario'
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'sede'],
                name='uq_usuario_sede',
                violation_error_message='El usuario ya está asignado a esa sede.',
            ),
        ]

    def __str__(self):
        return f'{self.usuario.nombre} — {self.sede}'
