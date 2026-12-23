"""Envío de correo por API HTTPS de Brevo (para hospedajes que bloquean SMTP, como Render gratis)."""
import json
import urllib.request
from email.utils import parseaddr

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class BrevoBackend(BaseEmailBackend):
    URL = 'https://api.brevo.com/v3/smtp/email'

    def send_messages(self, mensajes):
        enviados = 0
        for m in mensajes:
            nombre, remitente = parseaddr(m.from_email or settings.DEFAULT_FROM_EMAIL)
            cuerpo = {'sender': {'email': remitente, **({'name': nombre} if nombre else {})},
                      'to': [{'email': d} for d in m.to], 'subject': m.subject, 'textContent': m.body}
            peticion = urllib.request.Request(
                self.URL, data=json.dumps(cuerpo).encode('utf-8'), method='POST',
                headers={'api-key': settings.BREVO_API_KEY, 'content-type': 'application/json', 'accept': 'application/json'})
            try:
                urllib.request.urlopen(peticion, timeout=15).close()  # URLError/HTTPError son OSError: la vista los atrapa
            except OSError:
                if not self.fail_silently:
                    raise
                continue
            enviados += 1
        return enviados
