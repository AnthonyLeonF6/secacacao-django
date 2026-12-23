"""Fechas y horas en hora de Ecuador (UTC-5, sin horario de verano) y números con formato es-EC (RNF-10)."""
from datetime import datetime, timedelta, timezone

EC = timezone(timedelta(hours=-5))
MIN = 60 * 1000
DIA = 24 * 3600 * 1000


def ms(dt):
    return int(dt.timestamp() * 1000)


def de_ms(valor):
    return datetime.fromtimestamp(valor / 1000, tz=timezone.utc)


def _ec(valor_ms):
    return de_ms(valor_ms).astimezone(EC)


def hhmm(valor_ms):
    d = _ec(valor_ms)
    return f'{d.hour}:{d.minute:02d}'


def fecha_iso(valor_ms):
    return _ec(valor_ms).strftime('%Y-%m-%d')


def hoy_iso(ahora_ms=None):
    return fecha_iso(ahora_ms if ahora_ms is not None else ms(datetime.now(timezone.utc)))


def fecha_corta(iso):
    p = str(iso or '').split('-')
    return f'{p[2]}/{p[1]}/{p[0]}' if len(p) == 3 else (iso or '')


def inicio_dia(iso):
    """Instante (ms) del inicio del día ISO en Ecuador."""
    d = datetime.strptime(iso, '%Y-%m-%d').replace(tzinfo=EC)
    return ms(d)


def etiqueta_fecha(valor_ms, ahora_ms):
    dia, hoy, ayer = fecha_iso(valor_ms), fecha_iso(ahora_ms), fecha_iso(ahora_ms - DIA)
    if dia == hoy:
        return 'Hoy, ' + hhmm(valor_ms)
    if dia == ayer:
        return 'Ayer, ' + hhmm(valor_ms)
    return fecha_corta(dia) + ', ' + hhmm(valor_ms)


def etiqueta_frase_fecha(valor_ms, ahora_ms):
    t = etiqueta_fecha(valor_ms, ahora_ms)
    return t[0].lower() + t[1:] if t.startswith(('Hoy', 'Ayer')) else t


def num(n):
    """32,4 · 58 (coma decimal, máximo un decimal)."""
    if n is None:
        return '—'
    r = round(float(n) + 1e-9, 1)
    t = f'{r:.1f}'
    if t.endswith('.0'):
        t = t[:-2]
    return t.replace('.', ',')


def grados(n):
    return '—' if n is None else num(n) + ' °C'


def porc(n):
    return '—' if n is None else num(n) + ' %'
