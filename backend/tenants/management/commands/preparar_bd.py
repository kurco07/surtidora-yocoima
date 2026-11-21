import os
from getpass import getpass

import psycopg
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from psycopg import sql


class Command(BaseCommand):
    help = (
        'Prepara PostgreSQL para el proyecto: crea el usuario de la aplicación '
        '(DB_USER, sin privilegios de superusuario, para que el RLS se aplique) '
        'y la base de datos (DB_NAME) a su nombre. Se conecta con un superusuario '
        'de PostgreSQL (DB_ADMIN_USER / DB_ADMIN_PASSWORD, o lo pregunta).'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--recrear',
            action='store_true',
            help='Borra la base de datos existente y la crea de nuevo (pide confirmación).',
        )

    def handle(self, *args, **options):
        db = settings.DATABASES['default']
        nombre_bd, usuario_app, clave_app = db['NAME'], db['USER'], db['PASSWORD']
        if usuario_app == 'postgres':
            raise CommandError(
                'DB_USER no puede ser "postgres": un superusuario se salta el RLS. '
                'Usa un usuario propio, ej. DB_USER=surtidora_app.'
            )
        if not clave_app:
            raise CommandError('Falta DB_PASSWORD en backend/.env.')

        admin_usuario = os.environ.get('DB_ADMIN_USER') or 'postgres'
        admin_clave = os.environ.get('DB_ADMIN_PASSWORD') or getpass(
            f'Contraseña del superusuario "{admin_usuario}" de PostgreSQL: '
        )
        try:
            conexion = psycopg.connect(
                host=db['HOST'],
                port=db['PORT'],
                user=admin_usuario,
                password=admin_clave,
                dbname='postgres',
                autocommit=True,
            )
        except psycopg.OperationalError as error:
            raise CommandError(f'No se pudo conectar como "{admin_usuario}": {error}') from error

        with conexion:
            self._crear_o_actualizar_rol(conexion, usuario_app, clave_app)
            dueno = conexion.execute(
                'SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname = %s',
                [nombre_bd],
            ).fetchone()

            if dueno and options['recrear']:
                self._confirmar_borrado(nombre_bd)
                conexion.execute(
                    sql.SQL('DROP DATABASE {} WITH (FORCE)').format(sql.Identifier(nombre_bd))
                )
                self.stdout.write(f'Base de datos "{nombre_bd}" borrada.')
                dueno = None
            elif dueno and dueno[0] != usuario_app:
                raise CommandError(
                    f'La base "{nombre_bd}" ya existe y pertenece a "{dueno[0]}", no a '
                    f'"{usuario_app}". Sus tablas no quedarían protegidas por el RLS. '
                    'Ejecuta el comando con --recrear para crearla de nuevo (se borran sus datos).'
                )

            if dueno is None:
                conexion.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {} ENCODING 'UTF8'").format(
                        sql.Identifier(nombre_bd), sql.Identifier(usuario_app)
                    )
                )
                self.stdout.write(f'Base de datos "{nombre_bd}" creada, dueño "{usuario_app}".')
            else:
                self.stdout.write(f'La base "{nombre_bd}" ya existe y es de "{usuario_app}".')

        self.stdout.write(
            self.style.SUCCESS('Listo. Siguiente paso: python manage.py migrate')
        )

    def _crear_o_actualizar_rol(self, conexion, usuario, clave):
        existe = conexion.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', [usuario]).fetchone()
        # CREATEDB: lo necesita `manage.py test` para crear la base de pruebas.
        opciones = sql.SQL('LOGIN NOSUPERUSER NOBYPASSRLS CREATEDB PASSWORD {}').format(
            sql.Literal(clave)
        )
        accion = 'ALTER' if existe else 'CREATE'
        conexion.execute(
            sql.SQL('{} ROLE {} {}').format(sql.SQL(accion), sql.Identifier(usuario), opciones)
        )
        self.stdout.write(f'Usuario "{usuario}" {"actualizado" if existe else "creado"}.')

    def _confirmar_borrado(self, nombre_bd):
        self.stdout.write(
            self.style.WARNING(
                f'Se va a BORRAR la base de datos "{nombre_bd}" con todos sus datos.'
            )
        )
        respuesta = input(f'Escribe "{nombre_bd}" para confirmar: ')
        if respuesta.strip() != nombre_bd:
            raise CommandError('Cancelado: no se borró nada.')
