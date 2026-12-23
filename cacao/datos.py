"""Arma lo que muestran las pantallas a partir de la base de datos (siempre filtrado por usuario)."""
from datetime import datetime, timezone

from . import reglas
from .models import Alerta, Lectura, Lote
from .tiempo import MIN, de_ms, etiqueta_fecha, etiqueta_frase_fecha, fecha_corta, hoy_iso, inicio_dia, ms, DIA


def ahora_ms():
    return ms(datetime.now(timezone.utc))


def limites_de(ajustes):
    return {'hr': ajustes.limite_hr, 't': ajustes.limite_t}


def _dic(l):
    return {'ms': ms(l.tomada_en), 'hr': l.humedad, 't': l.temperatura}


def lecturas_de_dia(lote, iso):
    desde = inicio_dia(iso)
    qs = Lectura.objects.filter(lote=lote, tomada_en__gte=de_ms(desde), tomada_en__lt=de_ms(desde + DIA)).order_by('tomada_en')
    return [_dic(l) for l in qs]


def vistas(user, ajustes=None, ahora=None):
    """Un diccionario por lote con estado, últimas medidas y las lecturas de hoy."""
    ajustes = ajustes or user.ajustes
    ahora = ahora or ahora_ms()
    lim = limites_de(ajustes)
    hoy = hoy_iso(ahora)
    desde = de_ms(inicio_dia(hoy))
    pend = {}
    for a in Alerta.objects.filter(user=user, revisada_en__isnull=True).select_related('lote').order_by('-creada_en'):
        pend.setdefault(a.lote_id, a)
    out = []
    for lote in Lote.objects.filter(user=user).select_related('area', 'sensor'):
        hoy_l = [_dic(l) for l in lote.lecturas.filter(tomada_en__gte=desde).order_by('tomada_en')]
        ult_obj = lote.lecturas.order_by('-tomada_en').first()
        ultima = _dic(ult_obj) if ult_obj else None
        est, motivo = reglas.estado_lote(ultima, ahora, lim, pausado=lote.sensor.pausado, min_sin_lectura=ajustes.minutos_sin_lectura)
        v = {
            'lote': lote, 'id': lote.codigo, 'lote_id': lote.pk, 'area_nombre': lote.area.nombre,
            'sensor': lote.sensor, 'sensor_codigo': lote.sensor.codigo, 'bat': lote.sensor.bateria,
            'estado': est, 'riesgo': est == 'riesgo', 'ok': est == 'ok', 'off': est == 'off', 'motivo': motivo,
            'ultima': ultima, 't': ultima['t'] if ultima else None, 'hr': ultima['hr'] if ultima else None,
            'lecturas': hoy_l, 'eventos': reglas.momentos_inusuales(hoy_l),
            'inicio': fecha_corta(lote.fecha_inicio.isoformat()),
        }
        a = pend.get(lote.pk)
        if est == 'riesgo' and a:
            v['titulo_alerta'], v['valor_alerta'] = reglas.texto_alerta(a.tipo, a.valor, a.limite)
        elif est == 'riesgo':
            v['titulo_alerta'], v['valor_alerta'] = reglas.texto_alerta(motivo, ultima['hr'] if motivo == 'humedad' else ultima['t'], lim['hr'] if motivo == 'humedad' else lim['t'])
        out.append(v)
    return out


def alertas(user, ahora=None):
    ahora = ahora or ahora_ms()
    pend, hechas = [], []
    for a in Alerta.objects.filter(user=user).select_related('lote').order_by('-creada_en'):
        titulo, valor = reglas.texto_alerta(a.tipo, a.valor, a.limite)
        creada = ms(a.creada_en)
        d = {'id': a.pk, 'lote': a.lote.codigo, 'titulo': titulo, 'valor': valor, 'creada': etiqueta_fecha(creada, ahora)}
        if a.revisada_en:
            d['revisada'] = etiqueta_frase_fecha(ms(a.revisada_en), ahora)
            d['revisada_por'] = a.revisada_por
            hechas.append(d)
        else:
            pend.append(d)
    return pend, hechas


def contexto_base(user):
    """Cabecera: finca, usuario, estado Bluetooth, última lectura, alertas pendientes."""
    perfil = getattr(user, 'perfil', None)
    ahora = ahora_ms()
    vs = vistas(user, ahora=ahora)
    sin_con = sum(1 for v in vs if v['off'])
    if not vs:
        bt = 'Bluetooth: sin sensores vinculados'
    elif sin_con:
        bt = f'Bluetooth: {sin_con} ' + ('sensores sin conexión' if sin_con > 1 else 'sensor sin conexión')
    else:
        bt = f'Bluetooth: conectado · {len(vs)} ' + ('sensor' if len(vs) == 1 else 'sensores')
    ultimas = [v['ultima']['ms'] for v in vs if v['ultima']]
    return {
        'perfil': perfil, 'vistas': vs, 'ahora': ahora,
        'n_pendientes': Alerta.objects.filter(user=user, revisada_en__isnull=True).count(),
        'bt_texto': bt, 'bt_off': (not vs) or sin_con > 0,
        'ultima_lectura_ms': max(ultimas) if ultimas else None,
        'ajustes': user.ajustes,
    }
