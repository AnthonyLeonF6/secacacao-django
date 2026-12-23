"""Control de acceso por rol (usuario normal / administrador)."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.shortcuts import render


def solo_admin(vista):
    """Solo entra un usuario con rol administrador; si no, ve una página 403 clara."""
    @wraps(vista)
    @login_required
    def envuelta(request, *a, **k):
        perfil = getattr(request.user, 'perfil', None)
        if not (perfil and perfil.es_admin and request.user.is_active):
            return render(request, '403.html', status=403)
        return vista(request, *a, **k)
    return envuelta
