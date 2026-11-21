from django.db import migrations

ROLES = [
    ('Administrador', 'Configura precios, tasas, usuarios y aprueba sugerencias de compra.'),
    ('Cajero', 'Opera el POS, emite cotizaciones, aprueba pedidos online y cobra.'),
    ('Almacenista', 'Recibe mercancía, gestiona lotes, fracciona y registra mermas.'),
    ('Repartidor', 'Entrega pedidos y transmite su ubicación GPS.'),
    ('Encargado de Despacho', 'Asigna pedidos listos a los repartidores.'),
]


def crear_roles(apps, schema_editor):
    Rol = apps.get_model('usuarios', 'Rol')
    for nombre, descripcion in ROLES:
        Rol.objects.get_or_create(nombre=nombre, defaults={'descripcion': descripcion})


def borrar_roles(apps, schema_editor):
    Rol = apps.get_model('usuarios', 'Rol')
    Rol.objects.filter(nombre__in=[nombre for nombre, _ in ROLES]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('usuarios', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(crear_roles, borrar_roles),
    ]
