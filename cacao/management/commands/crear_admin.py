"""python manage.py crear_admin — crea (o promueve) un administrador ya confirmado."""
import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from cacao import servicios
from cacao.models import Perfil

User = get_user_model()


class Command(BaseCommand):
    help = 'Crea un administrador de SECACACAO (o convierte en administrador a un usuario existente por su correo).'

    def add_arguments(self, parser):
        parser.add_argument('--correo', required=True)
        parser.add_argument('--usuario', default='admin')
        parser.add_argument('--finca', default='Administración')
        parser.add_argument('--clave', help='Opcional. Si no la pones, se pide por teclado (más seguro).')

    def handle(self, *args, **o):
        correo = o['correo'].strip()
        existente = User.objects.filter(email__iexact=correo).first()
        if existente:
            servicios.fijar_rol(existente, Perfil.ADMIN)
            existente.is_active = True
            existente.save(update_fields=['is_active'])
            self.stdout.write(self.style.SUCCESS('%s ahora es administrador (cuenta activa).' % correo))
            return
        if User.objects.filter(username__iexact=o['usuario']).exists():
            raise CommandError('Ese usuario ya existe. Usa --usuario con otro nombre.')
        clave = o['clave'] or getpass.getpass('Contraseña del administrador: ')
        try:
            validate_password(clave)
        except ValidationError as e:
            raise CommandError('; '.join(e.messages))
        user = User.objects.create_user(username=o['usuario'], email=correo, password=clave, is_active=True)
        servicios.preparar_cuenta(user, o['finca'], o['usuario'])
        servicios.fijar_rol(user, Perfil.ADMIN)
        self.stdout.write(self.style.SUCCESS('Administrador creado. Ingresa con el correo %s.' % correo))
