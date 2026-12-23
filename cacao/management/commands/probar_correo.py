"""python manage.py probar_correo destino@gmail.com — envía un correo de prueba y muestra el error real si falla."""
from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Envía un correo de prueba con la configuración EMAIL_* del archivo .env'

    def add_arguments(self, parser):
        parser.add_argument('destino')

    def handle(self, *args, **o):
        self.stdout.write('Servidor: %s | usuario: %s | contraseña: %s caracteres' % (
            getattr(settings, 'EMAIL_HOST', '(consola)'), settings.EMAIL_HOST_USER or '(vacío)',
            len(getattr(settings, 'EMAIL_HOST_PASSWORD', '') or '')))
        if not settings.EMAIL_HOST_USER:
            self.stdout.write(self.style.WARNING('EMAIL_HOST_USER está vacío: el correo solo se imprime aquí abajo, no llega a Gmail.'))
        try:
            send_mail('Prueba SECACACAO', 'Si lees esto, el correo está bien configurado.', settings.DEFAULT_FROM_EMAIL, [o['destino']])
        except Exception as e:  # noqa: BLE001 — queremos mostrar cualquier error al estudiante
            self.stdout.write(self.style.ERROR('FALLÓ: %s: %s' % (type(e).__name__, e)))
            if 'Username and Password not accepted' in str(e) or '535' in str(e):
                self.stdout.write('Gmail rechazó la clave. Debe ser una «contraseña de aplicación» de 16 letras (no tu clave normal).')
            return
        self.stdout.write(self.style.SUCCESS('Enviado a %s. Revisa la bandeja y spam.' % o['destino']))
