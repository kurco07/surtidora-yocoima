"""Gestión del personal desde el panel (HU4). Solo la usa el administrador.

Reglas:
- Un administrador solo asigna las sedes a las que él mismo tiene acceso, y
  solo da "todas las sedes" si él lo tiene.
- Nadie se cambia su propio rol, ni se desactiva o elimina a sí mismo.
- Las contraseñas las genera el sistema (provisionales) y se muestran una vez.
"""

import secrets
from datetime import date

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from .models import Rol, Turno, Usuario, UsuarioSede


def clave_provisional():
    """12 caracteres fáciles de dictar (sin 0/O ni 1/l/I)."""
    letras = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789'
    return ''.join(secrets.choice(letras) for _ in range(12))


def roles_disponibles():
    """Nombres de los roles que se pueden asignar en esta empresa: sin área de
    despacho no existe el Encargado de Despacho."""
    from tenants.models import ConfiguracionTienda

    nombres = list(Rol.objects.values_list('nombre', flat=True))
    if not ConfiguracionTienda.actual().despacho_activo:
        nombres.remove(Rol.ENCARGADO_DESPACHO)
    return nombres


def turno_abierto(usuario):
    from caja.models import TurnoCaja

    return TurnoCaja.objects.select_related('caja').filter(usuario=usuario, estado=TurnoCaja.Estado.ABIERTO).first()


def _aplicar(empleado, datos, admin, errores):
    empleado.nombre = ' '.join((datos.get('nombre') or '').split())
    if not empleado.nombre:
        errores['nombre'] = 'Este campo es obligatorio.'

    email = (datos.get('email') or '').strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        errores['email'] = 'Escribe un correo válido.'
    else:
        # El email es único en toda la plataforma: se busca sin filtrar por empresa.
        otro = Usuario._base_manager.filter(email=email).exclude(pk=empleado.pk)
        if otro.exists():
            errores['email'] = 'Ese correo ya está registrado.'
    empleado.email = email

    rol = Rol.objects.filter(nombre=datos.get('rol')).first()
    if rol is None:
        errores['rol'] = 'Elige un rol.'
    elif rol.pk != empleado.rol_id and rol.nombre not in roles_disponibles():
        errores['rol'] = 'Esta tienda no tiene el área de despacho activada (ver Configuración).'
    elif empleado.pk == admin.pk and rol.pk != empleado.rol_id:
        errores['rol'] = 'No puedes cambiar tu propio rol.'
    else:
        empleado.rol = rol

    empleado.telefono = (datos.get('telefono') or '').strip() or None
    turno = datos.get('turno') or None
    if turno and turno not in Turno.values:
        errores['turno'] = 'Turno inválido.'
    empleado.turno = turno

    empleado.fecha_ingreso = None
    if datos.get('fecha_ingreso'):
        try:
            empleado.fecha_ingreso = date.fromisoformat(str(datos['fecha_ingreso']))
        except ValueError:
            errores['fecha_ingreso'] = 'Fecha no válida.'

    activo = bool(datos.get('activo', True))
    if not activo and empleado.pk == admin.pk:
        errores['activo'] = 'No puedes desactivar tu propia cuenta.'
    elif not activo and empleado.pk and (abierto := turno_abierto(empleado)):
        errores['activo'] = f'Tiene la {abierto.caja.nombre} abierta: debe cerrarla antes de desactivarlo.'
    empleado.is_active = activo


def _sedes(empleado, datos, admin, errores):
    """Sedes pedidas, limitadas a las del administrador. Las sedes del
    empleado que el administrador no ve se conservan."""
    propias = admin.sedes_permitidas().filter(activa=True)
    todas = bool(datos.get('acceso_todas_sedes'))
    if todas and not admin.acceso_todas_sedes:
        errores['sedes'] = 'Solo quien tiene acceso a todas las sedes puede darlo.'
    pedidas = set(str(s) for s in datos.get('sedes') or [])
    elegidas = [s for s in propias if str(s.id) in pedidas]
    if len(elegidas) != len(pedidas):
        errores['sedes'] = 'Solo puedes asignar sedes a las que tienes acceso.'
    ajenas = []
    if empleado.pk:
        ajenas = list(empleado.sedes.exclude(pk__in=propias.values('pk')))
    if not todas and not elegidas and not ajenas:
        errores['sedes'] = 'Asigna al menos una sede.'
    return todas, elegidas


def guardar_empleado(datos, admin, empleado=None):
    """Crea o actualiza un empleado. Al crearlo devuelve también su clave
    provisional (única vez que se ve). Lanza ValidationError por campo."""
    nuevo = empleado is None
    empleado = empleado or Usuario(tenant_id=admin.tenant_id)
    errores = {}
    _aplicar(empleado, datos, admin, errores)
    todas, sedes = _sedes(empleado, datos, admin, errores)
    if errores:
        raise ValidationError(errores)

    clave = None
    with transaction.atomic():
        empleado.acceso_todas_sedes = todas
        if nuevo:
            clave = clave_provisional()
            empleado.set_password(clave)
        try:
            empleado.save()
        except IntegrityError:
            raise ValidationError({'email': 'Ese correo ya está registrado.'})
        visibles = admin.sedes_permitidas().filter(activa=True)
        UsuarioSede.objects.filter(usuario=empleado, sede__in=visibles).exclude(sede__in=sedes).delete()
        for sede in sedes:
            UsuarioSede.objects.get_or_create(usuario=empleado, sede=sede)
    return empleado, clave


def restablecer_clave(empleado):
    clave = clave_provisional()
    empleado.set_password(clave)
    empleado.save(update_fields=['password'])
    return clave


def eliminar_empleado(empleado, admin):
    if empleado.pk == admin.pk:
        raise ValidationError('No puedes eliminar tu propia cuenta.')
    try:
        with transaction.atomic():
            empleado.delete()
    except ProtectedError:
        raise ValidationError(
            'Este empleado ya tiene ventas, turnos de caja o movimientos registrados. '
            'Desactívalo en lugar de eliminarlo para conservar el historial.'
        )

