from . import datos


def cabecera(request):
    """Datos que necesita la estructura (barra lateral, cabecera, contadores) en cada pantalla.
    Se calcula una sola vez por petición y las vistas lo reutilizan con request._base."""
    if not request.user.is_authenticated:
        return {}
    if not hasattr(request, '_base'):
        request._base = datos.contexto_base(request.user)
    return request._base


def sitio(request):
    """Datos globales para todas las páginas (etiqueta de Google opcional)."""
    from django.conf import settings
    import re
    gid = settings.GTM_ID
    return {'gtm_id': gid if re.fullmatch(r'(GTM|G|AW)-[A-Za-z0-9-]+', gid or '') else ''}
