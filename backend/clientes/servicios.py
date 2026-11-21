"""Cuentas de clientes en la tienda online (HU14)."""

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from catalogo.models import TipoCliente

from .models import Cliente


def registrar_cliente(datos):
    """Crea la cuenta de un cliente nuevo, siempre como Detal: el precio de
    mayorista lo asigna la tienda después de verificarlo. Lanza
    ValidationError con errores por campo."""
    errores = {}
    nombre = ' '.join((datos.get('nombre') or '').split())
    if not nombre:
        errores['nombre'] = 'Este campo es obligatorio.'

    email = (datos.get('email') or '').strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        errores['email'] = 'Escribe un correo válido.'
    else:
        # Un cliente registrado en caja con ese correo no se "reclama" desde la
        # web: podría ser mayorista y la cuenta quedaría en manos de cualquiera.
        if Cliente.objects.filter(email__iexact=email).exists():
            errores['email'] = 'Ese correo ya está registrado. Si eres cliente de la tienda, pide que te activen la cuenta.'

    clave = datos.get('clave') or ''
    try:
        validate_password(clave)
    except ValidationError as exc:
        errores['clave'] = ' '.join(exc.messages)

    documento = (datos.get('documento') or '').upper().replace('.', '').replace(' ', '') or None
    if documento and Cliente.objects.filter(documento=documento).exists():
        errores['documento'] = 'Ya hay un cliente con ese documento. Pide en la tienda que te activen la cuenta.'

    if errores:
        raise ValidationError(errores)

    cliente = Cliente(
        tipo_cliente=TipoCliente.objects.get(nombre=TipoCliente.DETAL),
        nombre=nombre,
        email=email,
        documento=documento,
        telefono=(datos.get('telefono') or '').strip() or None,
    )
    cliente.set_password(clave)
    cliente.save()
    return cliente
