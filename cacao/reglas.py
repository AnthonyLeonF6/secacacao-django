"""Reglas del documento del proyecto (Tabla III) y cálculos de las series. Sin dependencias de Django."""
import math


def _r(v):
    """Redondeo «hacia arriba en .5» como Math.round de JavaScript."""
    return math.floor(v + 0.5)

from .tiempo import MIN, hhmm

LIMITES_DEFECTO = {'hr': 75, 't': 45}
MINUTOS_SIN_LECTURA = 5      # RF-09
SALTO_HR = 8                 # puntos de HR
VENTANA_SALTO_MIN = 20       # minutos
HUECO_MIN = 10               # un silencio mayor a esto es un «momento inusual»


def estado_lote(ultima, ahora, limites, pausado=False, min_sin_lectura=MINUTOS_SIN_LECTURA):
    """'off' (sin conexión) · 'riesgo' · 'ok' según la última lectura {ms, hr, t}."""
    if not ultima:
        return 'off', None
    if pausado or ahora - ultima['ms'] > min_sin_lectura * MIN:
        return 'off', None
    if ultima['hr'] >= limites['hr']:
        return 'riesgo', 'humedad'
    if ultima['t'] >= limites['t']:
        return 'riesgo', 'temperatura'
    return 'ok', None


def lectura_en_riesgo(l, limites):
    return l['hr'] >= limites['hr'] or l['t'] >= limites['t']


def texto_alerta(tipo, valor, limite):
    from .tiempo import num
    if tipo == 'humedad':
        return 'Humedad ambiental elevada', f'{num(valor)} % HR · límite {num(limite)} %'
    return 'Temperatura elevada', f'{num(valor)} °C · límite {num(limite)} °C'


def momentos_inusuales(lecturas):
    """Silencios del sensor y saltos bruscos de humedad. lecturas: [{ms, hr, t}] ordenadas."""
    out = []
    for i in range(1, len(lecturas)):
        a, b = lecturas[i - 1], lecturas[i]
        if b['ms'] - a['ms'] > HUECO_MIN * MIN:
            medio = _r((a['ms'] + b['ms']) / 2 / MIN) * MIN
            out.append({
                'ms': medio, 'tipo': 'hueco', 'titulo': 'Sin lectura del sensor',
                'detalle': f"No llegaron datos entre las {hhmm(a['ms'])} y las {hhmm(b['ms'])}. Se recuperaron al reconectar.",
            })
    ultimo_salto = -math.inf
    for i in range(1, len(lecturas)):
        b = lecturas[i]
        minimo = math.inf
        j = i - 1
        while j >= 0 and b['ms'] - lecturas[j]['ms'] <= VENTANA_SALTO_MIN * MIN:
            minimo = min(minimo, lecturas[j]['hr'])
            j -= 1
        subida = b['hr'] - minimo
        if minimo != math.inf and subida >= SALTO_HR and b['ms'] - ultimo_salto > 30 * MIN:
            out.append({
                'ms': b['ms'], 'tipo': 'salto', 'titulo': 'Salto brusco de humedad',
                'detalle': f'Subió {_r(subida)} puntos de HR en {VENTANA_SALTO_MIN} minutos.',
            })
            ultimo_salto = b['ms']
    out.sort(key=lambda e: e['ms'])
    for k, e in enumerate(out):
        e['letra'] = chr(65 + (k % 26))
    return out


def _pct(v):
    return max(0.0, min(100.0, v))


def escala(metrica):
    if metrica == 'hr':
        return {'min': 50, 'max': 90, 'marcas': [90, 80, 70, 60, 50]}
    return {'min': 20, 'max': 50, 'marcas': [50, 40, 30, 20]}


def dominio_de(lecturas, ahora):
    if not lecturas:
        return {'desde': ahora - 3 * 60 * MIN, 'hasta': ahora}
    desde = lecturas[0]['ms']
    hasta = lecturas[-1]['ms']
    if hasta - desde < 60 * MIN:
        hasta = desde + 60 * MIN
    return {'desde': desde, 'hasta': hasta}


def geometria_grafico(lecturas, metrica, limite, dominio):
    """Todo en porcentajes 0–100 para dibujarlo con SVG/CSS. Los huecos van punteados en «gap»."""
    esc = escala(metrica)
    val = (lambda l: l['hr']) if metrica == 'hr' else (lambda l: l['t'])
    y = lambda v: _pct((esc['max'] - v) / (esc['max'] - esc['min']) * 100)
    t0, t1 = dominio['desde'], dominio['hasta']
    x = lambda m: _pct((m - t0) / (t1 - t0) * 100)

    line, gap, pen = [], [], False
    for i, l in enumerate(lecturas):
        px, py = f'{x(l["ms"]):.2f}', f'{y(val(l)):.1f}'
        prev = lecturas[i - 1] if i else None
        if prev and l['ms'] - prev['ms'] > HUECO_MIN * MIN:
            gap.append(f'M{x(prev["ms"]):.2f} {y(val(prev)):.1f} L{px} {py}')
            pen = False
        line.append(('L' if pen else 'M') + px + ' ' + py)
        pen = True

    horas = []
    m = math.ceil(t0 / (60 * MIN)) * 60 * MIN
    while m <= t1:
        horas.append({'label': hhmm(m), 'left': round(x(m), 2)})
        m += 60 * MIN

    muchas = len(lecturas) > 24
    puntos = []
    for i, l in enumerate(lecturas):
        ultima = i == len(lecturas) - 1
        if muchas and not ultima:
            continue
        r = 7 if ultima else 4.5
        puntos.append({'left': round(x(l['ms']), 2), 'top': round(y(val(l)), 2), 'r': r, 'riesgo': val(l) >= limite})

    return {
        'line': ' '.join(line), 'gap': ' '.join(gap), 'puntos': puntos, 'horas': horas,
        'limite_top': round(y(limite), 2),
        'marcas': [{'label': str(v), 'top': round(y(v), 2)} for v in esc['marcas']],
        'x': x,
    }


def porcentaje(v, a, b):
    if v is None:
        return 0
    return _r(_pct((v - a) / (b - a) * 100))
