from django.db import migrations

TIPOS = ['Detal', 'Mayorista']


def crear_tipos(apps, schema_editor):
    TipoCliente = apps.get_model('catalogo', 'TipoCliente')
    for nombre in TIPOS:
        TipoCliente.objects.get_or_create(nombre=nombre)


def borrar_tipos(apps, schema_editor):
    TipoCliente = apps.get_model('catalogo', 'TipoCliente')
    TipoCliente.objects.filter(nombre__in=TIPOS).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('catalogo', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(crear_tipos, borrar_tipos),
    ]
