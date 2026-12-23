"""Panel de administración de SECACACAO: gestiona las cuentas de la plataforma (solo rol administrador)."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import correo, servicios
from .models import Alerta, Lectura, Lote, Perfil
from .permisos import solo_admin
from .views_auth import _enviar

User = get_user_model()
POR_PAGINA = 25


def _otros_admins_activos(excluir):
    return User.objects.filter(perfil__rol=Perfil.ADMIN, is_active=True).exclude(pk=excluir.pk).exists()


@solo_admin
def administracion(request):
    q = request.GET.get('q', '').strip()[:60]
    filtro = request.GET.get('f', '')
    usuarios = User.objects.select_related('perfil').annotate(n_lotes=Count('lotes', distinct=True)).order_by('-date_joined')
    if q:
        usuarios = usuarios.filter(Q(email__icontains=q) | Q(perfil__usuario__icontains=q) | Q(perfil__finca__icontains=q))
    if filtro == 'admin':
        usuarios = usuarios.filter(perfil__rol=Perfil.ADMIN)
    elif filtro == 'sin_confirmar':
        usuarios = usuarios.filter(is_active=False)
    total = usuarios.count()
    p = request.GET.get('p', '1')
    pagina = max(int(p), 1) if p.isdigit() else 1
    lista = usuarios[(pagina - 1) * POR_PAGINA: pagina * POR_PAGINA]
    todos = User.objects.all()
    return render(request, 'cacao/administracion.html', {
        'titulo': 'Administración', 'pagina': 'admin', 'lista': lista, 'q': q, 'f': filtro,
        'total': total, 'pagina_n': pagina, 'hay_mas': total > pagina * POR_PAGINA,
        'metricas': [
            ('Cuentas', todos.count()), ('Activas', todos.filter(is_active=True).count()),
            ('Sin confirmar correo', todos.filter(is_active=False).count()),
            ('Administradores', Perfil.objects.filter(rol=Perfil.ADMIN).count()),
            ('Lotes registrados', Lote.objects.count()), ('Alertas pendientes', Alerta.objects.filter(revisada_en__isnull=True).count()),
            ('Lecturas guardadas', Lectura.objects.count()),
        ],
    })


def _objetivo(request, pk):
    return get_object_or_404(User.objects.select_related('perfil'), pk=pk)


@solo_admin
@require_POST
def cambiar_estado(request, pk):
    u = _objetivo(request, pk)
    if u.pk == request.user.pk:
        messages.error(request, 'No puedes desactivar tu propia cuenta.')
    elif u.is_active and u.perfil.es_admin and not _otros_admins_activos(u):
        messages.error(request, 'Debe quedar al menos un administrador activo.')
    else:
        u.is_active = not u.is_active
        u.save(update_fields=['is_active'])
        messages.success(request, 'Cuenta %s: %s.' % (u.perfil.usuario, 'activada' if u.is_active else 'desactivada'))
    return redirect(request.POST.get('volver') if request.POST.get('volver', '').startswith('/administracion/') else 'administracion')


@solo_admin
@require_POST
def cambiar_rol(request, pk):
    u = _objetivo(request, pk)
    nuevo = Perfil.PRODUCTOR if u.perfil.es_admin else Perfil.ADMIN
    if u.pk == request.user.pk:
        messages.error(request, 'No puedes quitarte tu propio rol de administrador.')
    elif nuevo == Perfil.ADMIN and not u.is_active:
        messages.error(request, 'Activa la cuenta antes de darle rol de administrador.')
    elif nuevo == Perfil.PRODUCTOR and not _otros_admins_activos(u):
        messages.error(request, 'Debe quedar al menos un administrador activo.')
    else:
        servicios.fijar_rol(u, nuevo)
        messages.success(request, '%s ahora es %s.' % (u.perfil.usuario, 'administrador' if nuevo == Perfil.ADMIN else 'usuario'))
    return redirect('administracion')


@solo_admin
@require_POST
def reenviar_a_usuario(request, pk):
    u = _objetivo(request, pk)
    if u.is_active:
        messages.error(request, 'Esa cuenta ya confirmó su correo.')
    else:
        fallo = _enviar(correo.enviar_confirmacion, u)
        messages.error(request, fallo) if fallo else messages.success(request, 'Correo de confirmación enviado a %s.' % u.email)
    return redirect('administracion')


@solo_admin
def eliminar_usuario(request, pk):
    """Pide confirmación antes de borrar (acción que no se puede deshacer)."""
    u = _objetivo(request, pk)
    if u.pk == request.user.pk:
        messages.error(request, 'No puedes eliminar tu propia cuenta desde aquí.')
        return redirect('administracion')
    if u.perfil.es_admin and not _otros_admins_activos(u):
        messages.error(request, 'Debe quedar al menos un administrador activo.')
        return redirect('administracion')
    if request.method == 'POST':
        nombre = u.perfil.usuario
        with transaction.atomic():
            Lote.objects.filter(user=u).delete()  # primero los lotes: áreas y sensores están protegidos mientras existan
            u.delete()
        messages.success(request, 'Cuenta %s eliminada con todos sus datos.' % nombre)
        return redirect('administracion')
    return render(request, 'cacao/administracion_eliminar.html', {
        'titulo': 'Eliminar cuenta', 'pagina': 'admin', 'u': u,
        'n_lotes': Lote.objects.filter(user=u).count(), 'n_lecturas': Lectura.objects.filter(lote__user=u).count(),
    })
