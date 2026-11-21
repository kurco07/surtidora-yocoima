"""Capturas de comprobantes de pago de la tienda online (HU16).

Se guardan en MEDIA_ROOT, que no se publica: solo se entregan por la API al
cliente dueño del pedido y al personal de la tienda. Se aceptan por su
contenido real (firma de bytes), no por la extensión que diga el archivo."""

import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError

MAXIMO_BYTES = 5 * 1024 * 1024

# (firma al inicio del archivo, extensión, tipo MIME)
FORMATOS = [
    (b'\xff\xd8\xff', 'jpg', 'image/jpeg'),
    (b'\x89PNG\r\n\x1a\n', 'png', 'image/png'),
    (b'%PDF-', 'pdf', 'application/pdf'),
]


def _formato(cabecera):
    for firma, extension, mime in FORMATOS:
        if cabecera.startswith(firma):
            return extension, mime
    # WEBP: "RIFF....WEBP"
    if cabecera[:4] == b'RIFF' and cabecera[8:12] == b'WEBP':
        return 'webp', 'image/webp'
    return None


def guardar_comprobante(tenant_id, archivo):
    """Guarda el archivo subido y devuelve su ruta relativa."""
    if archivo.size > MAXIMO_BYTES:
        raise ValidationError({'comprobante': 'El archivo pesa más de 5 MB.'})
    cabecera = archivo.read(16)
    archivo.seek(0)
    formato = _formato(cabecera)
    if formato is None:
        raise ValidationError({'comprobante': 'Sube una imagen JPG, PNG o WEBP, o un PDF.'})
    ruta = Path('comprobantes') / str(tenant_id) / f'{uuid.uuid4().hex}.{formato[0]}'
    destino = Path(settings.MEDIA_ROOT) / ruta
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, 'wb') as salida:
        for trozo in archivo.chunks():
            salida.write(trozo)
    return ruta.as_posix()


def abrir_comprobante(ruta):
    """(ruta absoluta, tipo MIME) de un comprobante guardado, o None."""
    if not ruta:
        return None
    base = Path(settings.MEDIA_ROOT).resolve()
    archivo = (base / ruta).resolve()
    # Nunca fuera de la carpeta de archivos privados.
    if base not in archivo.parents or not archivo.is_file():
        return None
    with open(archivo, 'rb') as entrada:
        formato = _formato(entrada.read(16))
    return (archivo, formato[1]) if formato else None
