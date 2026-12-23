"""Registro, confirmación por correo, ingreso, salida y recuperación de contraseña."""
import re
import smtplib

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils.encoding import force_str
from django.utils.http import url_has_allowed_host_and_scheme, urlsafe_base64_decode
from django.views.decorators.http import require_GET, require_POST

from . import correo, seguridad, servicios
from .models import Perfil

User = get_user_model()


def _clave_debil(clave, user=None):
    """Devuelve el primer motivo (en español) por el que la contraseña no sirve, o ''."""
    try:
        validate_password(clave, user)
    except ValidationError as e:
        m = e.messages[0]
        if 'too short' in m or 'demasiado corta' in m or 'muy corta' in m:
            return 'La contraseña necesita al menos 8 caracteres.'
        if 'too common' in m or 'común' in m:
            return 'Esa contraseña es muy común. Elige una más difícil de adivinar.'
        if 'entirely numeric' in m or 'numérica' in m:
            return 'La contraseña no puede ser solo números.'
        return 'La contraseña se parece demasiado a tus datos. Elige otra.'
    return ''


CORREO_OK = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]{2,}$')
ESPERA_REENVIO = 60  # segundos entre correos al mismo destinatario


def _usuario_libre(usuario):
    return not Perfil.objects.filter(usuario__iexact=usuario).exists() and not User.objects.filter(username__iexact=usuario).exists()


def _por_correo(correo_txt):
    return User.objects.filter(email__iexact=correo_txt.strip()).first()


def _enviar(fn, user):
    """Envía un correo; devuelve '' si salió bien o un mensaje de error en español."""
    try:
        fn(user)
        return ''
    except (smtplib.SMTPException, OSError, correo.ErrorEnvioCorreo) as exc:
        return str(exc) or 'No se pudo enviar el correo. Revisa la configuración del correo o inténtalo más tarde.'


def _en_espera(clave):
    if cache.get(clave):
        return True
    cache.set(clave, 1, ESPERA_REENVIO)
    return False


@require_GET
def usuario_disponible(request):
    u = request.GET.get('u', '').strip()
    return JsonResponse({'disponible': len(u) >= 3 and _usuario_libre(u)})


def crear_cuenta(request):
    if request.user.is_authenticated:
        return redirect('panel')
    f = {k: request.POST.get(k, '') for k in ('finca', 'usuario', 'correo', 'clave', 'clave2')}
    errores, general = {}, ''
    if request.method == 'POST':
        usuario, mail = f['usuario'].strip(), f['correo'].strip()
        if not f['finca'].strip():
            errores['finca'] = 'Escribe el nombre de tu finca.'
        elif len(f['finca'].strip()) > 80:
            errores['finca'] = 'El nombre de la finca puede tener hasta 80 caracteres.'
        if len(usuario) < 3:
            errores['usuario'] = 'El usuario necesita al menos 3 caracteres.'
        elif re.search(r'\s', usuario):
            errores['usuario'] = 'El usuario no puede tener espacios.'
        elif len(usuario) > 30:
            errores['usuario'] = 'El usuario puede tener hasta 30 caracteres.'
        elif not _usuario_libre(usuario):
            errores['usuario'] = 'Ese usuario ya existe. Elige otro.'
        if not mail:
            errores['correo'] = 'Escribe tu correo electrónico.'
        elif not CORREO_OK.match(mail):
            errores['correo'] = 'Escribe un correo válido, por ejemplo nombre@correo.com.'
        motivo = _clave_debil(f['clave'], User(username=usuario, email=mail))
        if motivo:
            errores['clave'] = motivo
        if f['clave2'] != f['clave']:
            errores['clave2'] = 'Las contraseñas no coinciden.'
        if not errores and _por_correo(mail):
            general = 'Ese correo ya tiene una cuenta. Inicia sesión.'
        if not errores and not general:
            try:
                with transaction.atomic():
                    user = User.objects.create_user(
                        username=usuario,
                        email=mail,
                        password=f['clave'],
                        is_active=False,
                    )
                    servicios.preparar_cuenta(user, f['finca'].strip(), usuario)
                    fallo = _enviar(correo.enviar_confirmacion, user)
                    if fallo:
                        raise correo.ErrorEnvioCorreo(fallo)
            except IntegrityError:
                general = 'Ese usuario o ese correo ya existe. Prueba con otros datos.'
            except correo.ErrorEnvioCorreo as exc:
                general = f'No se pudo enviar el correo de confirmación: {exc}'
            else:
                cache.set('reenvio:' + mail.lower(), 1, ESPERA_REENVIO)
                return render(request, 'cacao/revisa_correo.html', {'correo': mail, 'espera': ESPERA_REENVIO})
    f['clave'] = f['clave2'] = ''
    return render(request, 'cacao/crear_cuenta.html', {'f': f, 'errores': errores, 'general': general})


def confirmar_correo(request, uidb64, token):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    if user is not None and correo.token_confirmacion.check_token(user, token):
        user.is_active = True
        user.save(update_fields=['is_active'])
        messages.success(request, 'Correo verificado. Ya puedes iniciar sesión.')
    else:
        messages.error(request, 'El enlace de confirmación venció o ya se usó. Si aún no confirmaste tu correo, intenta entrar y pulsa «Reenviar correo de confirmación».')
    return redirect('ingresar')


@require_POST
def reenviar_confirmacion(request):
    mail = request.POST.get('correo', '').strip()
    destino = request.POST.get('volver', 'ingresar')
    if not CORREO_OK.match(mail):
        messages.error(request, 'Escribe un correo válido, por ejemplo nombre@correo.com.')
        return redirect('ingresar')
    if _en_espera('reenvio:' + mail.lower()):
        messages.error(request, 'Espera un minuto antes de pedir otro correo.')
        return redirect('ingresar') if destino != 'revisa' else render(request, 'cacao/revisa_correo.html', {'correo': mail, 'espera': ESPERA_REENVIO, 'aviso_error': 'Espera un minuto antes de pedir otro correo.'})
    user = _por_correo(mail)
    fallo = ''
    if user and not user.is_active:
        fallo = _enviar(correo.enviar_confirmacion, user)
    if destino == 'revisa':
        return render(request, 'cacao/revisa_correo.html', {'correo': mail, 'espera': ESPERA_REENVIO, 'aviso_ok': '' if fallo else 'Listo, te enviamos otro correo.', 'aviso_error': fallo})
    if fallo:
        messages.error(request, fallo)
    else:
        messages.success(request, 'Si ese correo tiene una cuenta sin confirmar, te enviamos otro correo de confirmación. Revisa también la carpeta de spam.')
    return redirect('ingresar')


def ingresar(request):
    if request.user.is_authenticated:
        return redirect('panel')
    mail, error, sin_confirmar = request.POST.get('correo', ''), '', False
    if request.method == 'POST':
        clave = request.POST.get('clave', '')
        if not mail.strip() or not clave:
            error = 'Escribe tu correo y tu contraseña.'
        elif not CORREO_OK.match(mail.strip()):
            error = 'Escribe un correo válido, por ejemplo nombre@correo.com.'
        else:
            user = _por_correo(mail)
            if seguridad.bloqueado(request, mail):
                error = 'Demasiados intentos fallidos. Espera 15 minutos o usa «Olvidé mi contraseña».'
            elif not user or not user.check_password(clave):
                seguridad.registrar_fallo(request, mail)
                error = 'Correo o contraseña incorrectos. Revísalos e inténtalo de nuevo.'
            elif not user.is_active:
                error = 'Aún no confirmaste tu correo. Abre el mensaje que te enviamos y pulsa el enlace.'
                sin_confirmar = True
            else:
                seguridad.limpiar(request, mail)
                login(request, user)
                destino = request.GET.get('next', '')
                seguro = url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}, require_https=request.is_secure())
                return redirect(destino if destino and seguro else 'panel')
    return render(request, 'cacao/ingresar.html', {'correo': mail.strip(), 'error': error, 'sin_confirmar': sin_confirmar})


@require_POST
def salir(request):
    logout(request)
    return redirect('ingresar')


def restablecer_pedir(request):
    mail, error = request.POST.get('correo', ''), ''
    if request.method == 'POST':
        if not CORREO_OK.match(mail.strip()):
            error = 'Escribe el correo con el que creaste tu cuenta.'
        else:
            user = _por_correo(mail)
            if user and user.is_active and not _en_espera('reset:' + mail.strip().lower()):
                fallo = _enviar(correo.enviar_restablecer, user)
                if fallo:
                    error = fallo
            if not error:
                messages.success(request, 'Si ese correo tiene una cuenta, te enviamos un enlace para crear una contraseña nueva.')
                return redirect('ingresar')
    return render(request, 'cacao/restablecer_pedir.html', {'correo': mail, 'error': error})


def restablecer_nueva(request, uidb64, token):
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uidb64)))
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None
    if user is None or not user.is_active or not default_token_generator.check_token(user, token):
        return render(request, 'cacao/restablecer_vencido.html')
    error = ''
    if request.method == 'POST':
        c1, c2 = request.POST.get('clave', ''), request.POST.get('clave2', '')
        if _clave_debil(c1, user):
            error = _clave_debil(c1, user)
        elif c1 != c2:
            error = 'Las contraseñas no coinciden.'
        elif user.check_password(c1):
            error = 'La nueva contraseña debe ser distinta de la anterior.'
        else:
            user.set_password(c1)
            user.save(update_fields=['password'])
            messages.success(request, 'Contraseña actualizada. Ya puedes iniciar sesión.')
            return redirect('ingresar')
    return render(request, 'cacao/restablecer_nueva.html', {'error': error})