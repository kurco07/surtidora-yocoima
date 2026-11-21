from django.db import migrations

NOMBRE = 'Gerente de sede'
DESCRIPCION = (
    'Gestiona sus sedes: ventas, lotes, caja y reportes de esas sedes. '
    'Ve el catálogo y los precios, pero no los modifica.'
)


def crear(apps, schema_editor):
    Rol = apps.get_model('usuarios', 'Rol')
    Rol.objects.get_or_create(nombre=NOMBRE, defaults={'descripcion': DESCRIPCION})


def borrar(apps, schema_editor):
    Rol = apps.get_model('usuarios', 'Rol')
    Rol.objects.filter(nombre=NOMBRE).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('usuarios', '0003_sedes'),
    ]

    operations = [
        migrations.RunPython(crear, borrar),
    ]
