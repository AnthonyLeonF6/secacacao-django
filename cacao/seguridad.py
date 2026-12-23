"""Cabeceras de seguridad y límite de intentos de ingreso."""
from django.core.cache import cache

INTENTOS_MAX = 5          # fallos permitidos
BLOQUEO_SEG = 15 * 60     # bloqueo de 15 minutos

def _csp():
    from django.conf import settings
    g = bool(settings.GTM_ID)
    extra_s = ' https://www.googletagmanager.com' if g else ''
    extra_i = ' https://www.googletagmanager.com https://www.google-analytics.com' if g else ''
    extra_c = ' https://www.google-analytics.com https://*.analytics.google.com https://*.googletagmanager.com' if g else ''
    return (
        "default-src 'self'; "
        "script-src 'self'%s; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data:%s; "
        "connect-src 'self'%s; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'" % (extra_s, extra_i, extra_c)
    )


class CabecerasSeguridad:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        r = self.get_response(request)
        r.headers.setdefault('Content-Security-Policy', _csp())
        r.headers.setdefault('Referrer-Policy', 'same-origin')
        r.headers.setdefault('Permissions-Policy', 'bluetooth=(self), camera=(), microphone=(), geolocation=(), payment=()')
        r.headers.setdefault('Cross-Origin-Opener-Policy', 'same-origin')
        if request.user.is_authenticated:
            r.headers['Cache-Control'] = 'no-store'  # las páginas privadas no se guardan en caché
        return r


def _clave(request, correo):
    ip = (request.META.get('REMOTE_ADDR') or '?')
    return 'intentos:%s:%s' % (ip, correo.strip().lower())


def bloqueado(request, correo):
    return cache.get(_clave(request, correo), 0) >= INTENTOS_MAX


def registrar_fallo(request, correo):
    k = _clave(request, correo)
    cache.set(k, cache.get(k, 0) + 1, BLOQUEO_SEG)


def limpiar(request, correo):
    cache.delete(_clave(request, correo))
