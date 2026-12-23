"""Correos de confirmación de cuenta y de restablecer contraseña (enlaces firmados, válidos 3 días)."""
from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


class TokenConfirmacion(PasswordResetTokenGenerator):
    """Incluye is_active: el enlace deja de servir en cuanto la cuenta se confirma (un solo uso)."""
    def _make_hash_value(self, user, timestamp):
        return f'{user.pk}{user.is_active}{user.email}{timestamp}'


token_confirmacion = TokenConfirmacion()


def _enlace(nombre, user, generador):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    return settings.SITE_URL + reverse(nombre, args=[uid, generador.make_token(user)])


def enviar_confirmacion(user):
    url = _enlace('confirmar_correo', user, token_confirmacion)
    perfil = getattr(user, 'perfil', None)
    cuerpo = (
        f'Hola {perfil.usuario if perfil else user.username},\n\n'
        'Gracias por crear tu cuenta en SECACACAO, la app para vigilar el secado de tu cacao.\n'
        'Para activarla, confirma tu correo con este enlace:\n\n'
        f'{url}\n\n'
        'El enlace vale por 3 días. Si no creaste esta cuenta, ignora este mensaje.\n\n'
        'SECACACAO'
    )
    send_mail('Confirma tu correo en SECACACAO', cuerpo, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)


def enviar_restablecer(user):
    url = _enlace('restablecer_nueva', user, default_token_generator)
    perfil = getattr(user, 'perfil', None)
    cuerpo = (
        f'Hola {perfil.usuario if perfil else user.username},\n\n'
        'Recibimos una solicitud para crear una contraseña nueva en SECACACAO. Usa este enlace:\n\n'
        f'{url}\n\n'
        'El enlace vale por 3 días. Si no lo pediste, ignora este mensaje: tu contraseña no cambia.\n\n'
        'SECACACAO'
    )
    send_mail('Restablece tu contraseña de SECACACAO', cuerpo, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
