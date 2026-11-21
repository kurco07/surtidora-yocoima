"""Pantalla de Configuración del panel: datos del negocio, tienda online,
quién atiende los pedidos online y la tasa de cambio de cada sede."""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import ConfiguracionTienda, PersonalizacionMarca

TEXTOS = ['pago_movil', 'transferencia', 'zelle', 'direccion']
CORTOS = {'rif': 20, 'telefono': 30, 'horario': 120}
INTERRUPTORES = ['delivery_activo', 'efectivo_al_retirar', 'cajero_aprueba_pedidos', 'despacho_activo']


def _limpio(valor):
    return (valor or '').strip() or None


def guardar_configuracion(datos, tenant):
    """Guarda lo que venga en `datos` (las claves que no vienen no se tocan).
    No deja apagar el área de despacho si hay encargados de despacho activos."""
    from usuarios.models import Rol, Usuario

    errores = {}
    config = ConfiguracionTienda.objects.filter(tenant=tenant).first() or ConfiguracionTienda(tenant=tenant)

    nombre = datos.get('nombre')
    if nombre is not None and not nombre.strip():
        errores['nombre'] = 'El nombre del negocio es obligatorio.'
    for campo in TEXTOS:
        if campo in datos:
            setattr(config, campo, _limpio(datos[campo]))
    for campo, largo in CORTOS.items():
        if campo in datos:
            valor = _limpio(datos[campo])
            if valor and len(valor) > largo:
                errores[campo] = f'Máximo {largo} caracteres.'
            setattr(config, campo, valor)
    for campo in INTERRUPTORES:
        if campo in datos:
            setattr(config, campo, bool(datos[campo]))
    if 'costo_delivery' in datos:
        try:
            costo = Decimal(str(datos['costo_delivery'] or 0))
            if not costo.is_finite() or costo < 0:
                raise InvalidOperation
            config.costo_delivery = costo.quantize(Decimal('0.01'))
        except InvalidOperation:
            errores['costo_delivery'] = 'Escribe un monto válido (0 o más).'

    if not config.despacho_activo:
        encargados = Usuario.objects.filter(
            tenant=tenant, rol__nombre=Rol.ENCARGADO_DESPACHO, is_active=True
        ).values_list('nombre', flat=True)
        if encargados:
            errores['despacho_activo'] = (
                f'Hay encargados de despacho activos ({", ".join(encargados)}). '
                'Cámbiales el rol en Personal (o desactívalos) antes de apagar el área de despacho.'
            )
    if errores:
        raise ValidationError(errores)

    with transaction.atomic():
        config.save()
        if nombre is not None:
            marca = PersonalizacionMarca.objects.filter(tenant=tenant).first() or PersonalizacionMarca(tenant=tenant)
            marca.nombre_mostrado = nombre.strip()[:150]
            marca.save()
    return config


def registrar_tasa(sede, usuario, datos):
    """Nueva tasa del día para una sede: rige desde este momento (las
    ventas ya hechas conservan la suya)."""
    from caja.models import TasaCambio

    errores = {}
    try:
        tasa = Decimal(str(datos.get('tasa') or ''))
        if not tasa.is_finite() or tasa <= 0:
            raise InvalidOperation
    except InvalidOperation:
        errores['tasa'] = 'Escribe la tasa (bolívares por 1 USD), mayor que cero.'
    fuente = (datos.get('fuente') or '').strip()[:50] or 'BCV'
    if errores:
        raise ValidationError(errores)
    return TasaCambio.objects.create(
        sede=sede, tasa=tasa.quantize(Decimal('0.0001')), fuente=fuente, vigente_desde=timezone.now(), usuario=usuario
    )
