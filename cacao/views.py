"""Pantallas de la aplicación (panel, lote, alertas, historial, registro, configuración, ayuda) y su API."""
import json
import re
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from . import datos, reglas, servicios
from .context_processors import cabecera
from .models import Alerta, Area, Lote, Sensor
from .tiempo import fecha_corta, grados, hoy_iso, hhmm, inicio_dia, ms, porc


def _base(request):
    return cabecera(request)


# ----------------------------------------------------------------------------- panel
@login_required
def panel(request):
    b = _base(request)
    vs = b['vistas']
    pend, _ = datos.alertas(request.user, b['ahora'])
    eventos = []
    for v in vs:
        for e in v['eventos']:
            eventos.append({**e, 'lote': v['id']})
    eventos.sort(key=lambda e: -e['ms'])
    return render(request, 'cacao/panel.html', {
        'titulo': 'Panel de secado', 'pagina': 'panel', 'primera': pend[0] if pend else None,
        'eventos_hoy': eventos, 'refrescar': True,
    })


# ----------------------------------------------------------------------------- lote
@login_required
def lote(request, codigo):
    b = _base(request)
    v = next((x for x in b['vistas'] if x['id'].lower() == codigo.lower()), None)
    if not v:
        raise Http404
    lim = datos.limites_de(b['ajustes'])
    hora = hhmm(v['ultima']['ms']) if v['ultima'] else '—'
    dom = ('De ' + hhmm(v['lecturas'][0]['ms']) + ' a ' + hhmm(v['lecturas'][-1]['ms'])) if v['lecturas'] else 'Sin lecturas hoy'
    return render(request, 'cacao/lote.html', {
        'titulo': 'Lote ' + v['id'], 'pagina': 'panel', 'v': v, 'hora': hora, 'dominio_txt': dom,
        'lim': lim, 'refrescar': True,
        'medidas': [
            {'rotulo': 'Temperatura', 'valor': grados(v['t']), 'fill': reglas.porcentaje(v['t'], 20, 50),
             'limite_pos': reglas.porcentaje(lim['t'], 20, 50), 'riesgo': v['t'] is not None and v['t'] >= lim['t'], 'limite_txt': f"Límite {lim['t']} °C"},
            {'rotulo': 'Humedad del aire', 'valor': '—' if v['hr'] is None else porc(v['hr']) + ' HR', 'fill': reglas.porcentaje(v['hr'], 50, 90),
             'limite_pos': reglas.porcentaje(lim['hr'], 50, 90), 'riesgo': v['hr'] is not None and v['hr'] >= lim['hr'], 'limite_txt': f"Límite {lim['hr']} %"},
        ],
    })


@login_required
@require_POST
def reconectar_sensor(request, codigo):
    lt = get_object_or_404(Lote, user=request.user, codigo__iexact=codigo)
    s = lt.sensor
    if s.simulado:
        s.pausado = False
        s.save(update_fields=['pausado'])
        servicios.registrar_lectura(lt, *_siguiente(lt))
        messages.success(request, 'Sensor reconectado')
    else:
        messages.info(request, 'Sensor real: abre la pantalla del lote y pulsa «Conectar por Bluetooth».')
    return redirect('lote', codigo=lt.codigo)


def _siguiente(lote):
    ult = lote.lecturas.order_by('-tomada_en').first()
    hr0, t0 = (ult.humedad, ult.temperatura) if ult else (60, 30)
    return t0, hr0


# ----------------------------------------------------------------------------- alertas
@login_required
def alertas(request):
    b = _base(request)
    pend, hechas = datos.alertas(request.user, b['ahora'])
    tab = 'done' if request.GET.get('tab') == 'done' else 'pend'
    return render(request, 'cacao/alertas.html', {'titulo': 'Alertas', 'pagina': 'alertas', 'pend': pend, 'hechas': hechas, 'tab': tab})


@login_required
@require_POST
def revisar_alerta(request, pk):
    a = get_object_or_404(Alerta, pk=pk, user=request.user)
    if a.revisada_en is None:
        a.revisada_en = timezone.now()
        a.revisada_por = request.user.perfil.usuario
        a.save(update_fields=['revisada_en', 'revisada_por'])
    messages.success(request, f'Revisión del lote {a.lote.codigo} registrada')
    return redirect('alertas')


# ----------------------------------------------------------------------------- historial
FILAS = 12


@login_required
def historial(request):
    b = _base(request)
    vs = b['vistas']
    lim = datos.limites_de(b['ajustes'])
    hoy = hoy_iso(b['ahora'])
    ctx = {'titulo': 'Historial', 'pagina': 'historial', 'hoy': hoy}
    if not vs:
        return render(request, 'cacao/historial.html', ctx)
    sel = next((v for v in vs if v['id'].lower() == request.GET.get('lote', '').lower()), vs[0])
    fecha = request.GET.get('fecha', hoy)
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', fecha):
        fecha = hoy
    try:
        date.fromisoformat(fecha)
    except ValueError:
        fecha = hoy
    if fecha > hoy:
        fecha = hoy
    metrica = 't' if request.GET.get('metrica') == 't' else 'hr'
    es_hoy = fecha == hoy
    lecturas = sel['lecturas'] if es_hoy else datos.lecturas_de_dia(sel['lote'], fecha)
    eventos = reglas.momentos_inusuales(lecturas)
    filas = [{'ms': l['ms'], 't': grados(l['t']), 'hr': porc(l['hr']), 'estado': 'riesgo' if reglas.lectura_en_riesgo(l, lim) else 'ok'} for l in lecturas]
    filas += [{'ms': e['ms'], 't': '—', 'hr': '—', 'estado': 'off'} for e in eventos if e['tipo'] == 'hueco']
    filas.sort(key=lambda f: -f['ms'])
    ctx.update({
        'sel': sel, 'fecha': fecha, 'fecha_corta': fecha_corta(fecha), 'metrica': metrica, 'es_hoy': es_hoy,
        'lecturas': lecturas, 'eventos': eventos, 'filas': filas[:FILAS], 'n_filas': len(filas), 'max_filas': FILAS,
        'limite': lim['hr'] if metrica == 'hr' else lim['t'],
    })
    return render(request, 'cacao/historial.html', ctx)


# ----------------------------------------------------------------------------- registrar lote
@login_required
def registrar_lote(request):
    b = _base(request)
    areas = list(Area.objects.filter(user=request.user))
    sensores = list(Sensor.objects.filter(user=request.user))
    en_uso = {l.sensor_id: l for l in Lote.objects.filter(user=request.user)}
    hoy = hoy_iso(b['ahora'])
    f = {'codigo': '', 'fecha': hoy, 'area': str(areas[0].pk) if areas else '', 'sensor': ''}
    errores = {}
    if request.method == 'GET':  # al volver de elegir un sensor Bluetooth real se conserva lo escrito
        f.update({k: request.GET.get(k, f[k]).strip()[:40] for k in f})
    if request.method == 'POST':
        f.update({k: request.POST.get(k, '').strip() for k in f})
        cod = f['codigo'].upper()
        if not cod:
            errores['codigo'] = 'Escribe un código para el lote.'
        elif len(cod) > 12:
            errores['codigo'] = 'El código puede tener hasta 12 caracteres.'
        elif not re.fullmatch(r'[A-Z0-9ÁÉÍÓÚÑ_.-]+', cod):
            errores['codigo'] = 'Usa solo letras, números, guion (-) o punto en el código.'
        elif Lote.objects.filter(user=request.user, codigo__iexact=cod).exists():
            errores['codigo'] = f'Ya existe un lote con el código {cod}. Usa otro.'
        try:
            fecha = date.fromisoformat(f['fecha'])
            if fecha > date.fromisoformat(hoy):
                errores['fecha'] = 'La fecha de inicio no puede ser futura.'
        except ValueError:
            fecha = None
            errores['fecha'] = 'Elige la fecha de inicio.'
        area = next((a for a in areas if str(a.pk) == f['area']), None)
        if not area:
            errores['area'] = 'Primero agrega un área de secado en Configuración.' if not areas else 'Elige un área de secado.'
        sensor = next((s for s in sensores if str(s.pk) == f['sensor']), None)
        if not sensor:
            errores['sensor'] = 'Busca y elige un sensor disponible.'
        elif sensor.pk in en_uso:
            errores['sensor'] = 'Ese sensor ya está en uso por otro lote.'
        if not errores:
            try:
                with transaction.atomic():
                    Lote.objects.create(user=request.user, codigo=cod, area=area, sensor=sensor, fecha_inicio=fecha)
            except IntegrityError:
                errores['general'] = 'No se pudo guardar el lote. Revisa que el código y el sensor no estén repetidos.'
            else:
                messages.success(request, f'Lote {cod} guardado')
                return redirect('panel')
    return render(request, 'cacao/registrar_lote.html', {
        'titulo': 'Registrar lote', 'pagina': 'registrar', 'f': f, 'errores': errores, 'areas': areas, 'hoy': hoy,
        'sensores': [{'s': s, 'dueno': en_uso.get(s.pk)} for s in sensores],
        'escaneado': request.method == 'POST' or request.GET.get('buscar') == '1',
    })


# ----------------------------------------------------------------------------- configuración
@login_required
def configuracion(request):
    b = _base(request)
    areas = [{'a': a, 'n': a.lotes.count()} for a in Area.objects.filter(user=request.user)]
    vs = b['vistas']
    return render(request, 'cacao/configuracion.html', {
        'titulo': 'Configuración', 'pagina': 'config', 'areas': areas, 'n_areas': len(areas),
        'sensor_demo': vs[-1]['sensor'] if vs else None,
        'limites_defecto': reglas.LIMITES_DEFECTO,
    })


@login_required
@require_POST
def guardar_finca(request):
    v = request.POST.get('finca', '').strip()
    if not v:
        messages.error(request, 'Escribe un nombre para la finca')
    elif len(v) > 80:
        messages.error(request, 'El nombre de la finca puede tener hasta 80 caracteres.')
    else:
        p = request.user.perfil
        p.finca = v
        p.save(update_fields=['finca'])
        messages.success(request, 'Nombre de la finca actualizado')
    return redirect('configuracion')


@login_required
@require_POST
def agregar_area(request):
    v = request.POST.get('nombre', '').strip()
    if not v:
        messages.error(request, 'Escribe el nombre del área.')
    elif Area.objects.filter(user=request.user, nombre__iexact=v).exists():
        messages.error(request, 'Esa área ya existe.')
    elif len(v) > 40:
        messages.error(request, 'El nombre del área puede tener hasta 40 caracteres.')
    else:
        Area.objects.create(user=request.user, nombre=v)
        messages.success(request, f'Área «{v}» agregada')
    return redirect('configuracion')


@login_required
@require_POST
def quitar_area(request, pk):
    a = get_object_or_404(Area, pk=pk, user=request.user)
    if a.lotes.exists():
        messages.error(request, 'No se puede quitar un área que tiene lotes.')
    elif Area.objects.filter(user=request.user).count() <= 1:
        messages.error(request, 'Debe quedar al menos un área de secado.')
    else:
        nombre = a.nombre
        a.delete()
        messages.success(request, f'Área «{nombre}» eliminada')
    return redirect('configuracion')


@login_required
@require_POST
def restablecer_limites(request):
    aj = request.user.ajustes
    aj.limite_hr, aj.limite_t = reglas.LIMITES_DEFECTO['hr'], reglas.LIMITES_DEFECTO['t']
    aj.save(update_fields=['limite_hr', 'limite_t'])
    messages.success(request, 'Límites restablecidos')
    return redirect('configuracion')


@login_required
@require_POST
def cambiar_ajustes(request):
    """Guarda al instante un cambio de la pantalla de configuración (límites e interruptores)."""
    try:
        datos_json = json.loads(request.body or '{}')
    except ValueError:
        return JsonResponse({'ok': False, 'error': 'Datos no válidos.'}, status=400)
    aj = request.user.ajustes
    rangos = {'limite_hr': (60, 90), 'limite_t': (35, 55)}
    for campo in ('limite_hr', 'limite_t'):
        if campo in datos_json:
            try:
                v = int(datos_json[campo])
            except (TypeError, ValueError):
                return JsonResponse({'ok': False, 'error': 'Valor no válido.'}, status=400)
            lo, hi = rangos[campo]
            setattr(aj, campo, max(lo, min(hi, v)))
    for campo in ('alerta_nodo', 'aviso_telefono', 'simulacion'):
        if campo in datos_json:
            setattr(aj, campo, bool(datos_json[campo]))
    aj.save()
    return JsonResponse({'ok': True, 'limite_hr': aj.limite_hr, 'limite_t': aj.limite_t})


@login_required
@require_POST
def alternar_pausa(request, pk):
    s = get_object_or_404(Sensor, pk=pk, user=request.user, simulado=True)
    s.pausado = not s.pausado
    s.save(update_fields=['pausado'])
    return redirect('configuracion')


@login_required
@require_POST
def cargar_demo(request):
    try:
        servicios.cargar_demo(request.user)
        messages.success(request, 'Datos de demostración cargados')
    except ValueError as e:
        messages.error(request, str(e))
    return redirect('panel')


@login_required
def ayuda(request):
    return render(request, 'cacao/ayuda.html', {'titulo': 'Ayuda', 'pagina': 'ayuda'})


# ----------------------------------------------------------------------------- API (JavaScript)
def _alertas_json(alertas):
    out = []
    for a in alertas:
        t, v = reglas.texto_alerta(a.tipo, a.valor, a.limite)
        out.append({'lote': a.lote.codigo, 'titulo': t, 'valor': v})
    return out


@login_required
@require_POST
def api_simular(request):
    nuevas = servicios.simular(request.user)
    return JsonResponse({'ok': True, 'alertas': _alertas_json(nuevas)})


@login_required
@require_POST
def api_lectura(request):
    """Lectura real recibida por Bluetooth desde el navegador."""
    try:
        d = json.loads(request.body or '{}')
        sensor = Sensor.objects.get(pk=int(d['sensor']), user=request.user)
        t, h = float(d['temperatura']), float(d['humedad'])
    except (KeyError, TypeError, ValueError, Sensor.DoesNotExist):
        return JsonResponse({'ok': False, 'error': 'Datos no válidos.'}, status=400)
    if not (-20 <= t <= 80 and 0 <= h <= 100):
        return JsonResponse({'ok': False, 'error': 'Lectura fuera de rango.'}, status=400)
    lote = Lote.objects.filter(user=request.user, sensor=sensor).first()
    if not lote:
        return JsonResponse({'ok': False, 'error': 'El sensor no está vinculado a un lote.'}, status=400)
    if 'bateria' in d and isinstance(d['bateria'], int) and 0 <= d['bateria'] <= 100:
        sensor.bateria = d['bateria']
        sensor.save(update_fields=['bateria'])
    _, alerta = servicios.registrar_lectura(lote, t, h)
    return JsonResponse({'ok': True, 'alertas': _alertas_json([alerta] if alerta else [])})


@login_required
@require_POST
def api_sensor_ble(request):
    """Registra un sensor Bluetooth real elegido en el navegador."""
    try:
        d = json.loads(request.body or '{}')
        ble_id = str(d['ble_id'])[:120]
    except (KeyError, ValueError):
        return JsonResponse({'ok': False, 'error': 'Datos no válidos.'}, status=400)
    s = Sensor.objects.filter(user=request.user, ble_id=ble_id).first()
    if not s:
        n = Sensor.objects.filter(user=request.user).count() + 1
        codigo = f'S-{n:02d}'
        while Sensor.objects.filter(user=request.user, codigo=codigo).exists():
            n += 1
            codigo = f'S-{n:02d}'
        s = Sensor.objects.create(user=request.user, codigo=codigo, bateria=100, simulado=False, ble_id=ble_id)
    return JsonResponse({'ok': True, 'id': s.pk, 'codigo': s.codigo})
