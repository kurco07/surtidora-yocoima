from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from tenants.contexto import usar_tenant
from tenants.models import PersonalizacionMarca, Sede, Tenant


class Command(BaseCommand):
    help = 'Crea una empresa con sus sedes y su personalización de marca.'

    def add_arguments(self, parser):
        parser.add_argument('nombre', help='Nombre de la empresa, ej. "Surtidora Yocoima".')
        parser.add_argument(
            '--sedes', nargs='+', required=True, help='Nombres de las sedes, ej. --sedes "Sede 1" "Sede 2".'
        )
        parser.add_argument('--slug', help='Identificador para la URL (por defecto, sale del nombre).')

    def handle(self, *args, nombre, sedes, slug=None, **options):
        slug = slug or slugify(nombre)
        if Tenant.objects.filter(slug=slug).exists():
            raise CommandError(f'Ya existe una empresa con el slug "{slug}".')

        with transaction.atomic():
            tenant = Tenant.objects.create(nombre=nombre, slug=slug)
            with usar_tenant(tenant.id):
                for nombre_sede in sedes:
                    Sede.objects.create(nombre=nombre_sede)
                PersonalizacionMarca.objects.create(nombre_mostrado=nombre)

        self.stdout.write(
            self.style.SUCCESS(
                f'Empresa "{nombre}" creada (slug: {slug}) con {len(sedes)} sede(s): {", ".join(sedes)}.'
            )
        )
