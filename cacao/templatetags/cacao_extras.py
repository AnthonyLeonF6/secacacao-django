from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

from .. import reglas, tiempo

register = template.Library()

_P = {
    'check': '<path d="M5 12l5 5 9-10" />',
    'exclamacion': '<path d="M12 4v10M12 19h.01" />',
    'cruz': '<path d="M6 6l12 12M18 6L6 18" />',
    'triangulo': '<path d="M12 3l10 18H2z" /><path d="M12 10v5M12 18h.01" />',
    'circuloCheck': '<circle cx="12" cy="12" r="9" /><path d="M8 12l3 3 5-6" />',
    'circuloCruz': '<circle cx="12" cy="12" r="9" /><path d="M8 8l8 8M16 8l-8 8" />',
    'circuloAviso': '<circle cx="12" cy="12" r="9" /><path d="M12 7v6M12 16.5h.01" />',
    'panel': '<rect x="3" y="3" width="7" height="9" rx="1.5" /><rect x="14" y="3" width="7" height="5" rx="1.5" /><rect x="14" y="12" width="7" height="9" rx="1.5" /><rect x="3" y="16" width="7" height="5" rx="1.5" />',
    'campana': '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />',
    'grafico': '<path d="M3 3v18h18" /><path d="M7 15l4-4 3 3 5-6" />',
    'mas': '<circle cx="12" cy="12" r="9" /><path d="M12 8v8M8 12h8" />',
    'masSolo': '<path d="M12 5v14M5 12h14" />',
    'ajustes': '<path d="M4 6h8M18 6h2M4 12h2M12 12h8M4 18h10M20 18h0" /><circle cx="15" cy="6" r="2.5" /><circle cx="9" cy="12" r="2.5" /><circle cx="17" cy="18" r="2.5" />',
    'ayuda': '<circle cx="12" cy="12" r="9" /><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7" /><path d="M12 17h.01" />',
    'salir': '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" /><path d="M16 17l5-5-5-5M21 12H9" />',
    'basura': '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" />',
    'bluetooth': '<path d="M7 7l10 10-5 5V2l5 5L7 17" />',
    'atras': '<path d="M15 5l-7 7 7 7" />',
    'sobre': '<rect x="3" y="5" width="18" height="14" rx="2" /><path d="M3 7l9 6 9-6" />',
    'sinInternet': '<path d="M2 8.8a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0M8.5 16a5 5 0 0 1 7 0M12 20h.01" /><path d="M3 3l18 18" />',
}


@register.simple_tag
def icono(nombre, size=20, sw=2, color='currentColor'):
    return format_html(
        '<svg width="{0}" height="{0}" viewBox="0 0 24 24" fill="none" stroke="{1}" stroke-width="{2}" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" style="flex:none">{3}</svg>',
        size, color, sw, mark_safe(_P[nombre]),
    )


register.filter('num', tiempo.num)
register.filter('grados', tiempo.grados)
register.filter('porc', tiempo.porc)
register.filter('hhmm', tiempo.hhmm)


@register.filter
def punto(valor):
    """Número con punto decimal (para atributos CSS/SVG, que no aceptan coma)."""
    return str(valor).replace(',', '.')


@register.inclusion_tag('cacao/_estado.html')
def estado(codigo, corto=False):
    t = {'ok': ('badge--ok', 'check', 'SIN ALERTA', 'Sin alerta'),
         'riesgo': ('badge--riesgo', 'exclamacion', 'RIESGO', '! Riesgo'),
         'off': ('badge--off', 'cruz', 'SIN CONEXIÓN', 'Sin conexión')}[codigo]
    return {'clase': t[0], 'icono': t[1], 'texto': t[2], 'corto': corto, 'texto_corto': t[3]}


@register.inclusion_tag('cacao/_grafico.html')
def grafico(lecturas, metrica, limite, eventos, alto, ahora):
    dominio = reglas.dominio_de(lecturas, ahora)
    g = reglas.geometria_grafico(lecturas, metrica, limite, dominio)
    pins = [{'left': round(g['x'](e['ms']), 2), 'letra': e['letra']} for e in eventos]
    return {
        'g': g, 'pins': pins, 'alto': alto, 'limite': limite, 'unidad': ' %' if metrica == 'hr' else ' °C',
        'nombre': 'humedad' if metrica == 'hr' else 'temperatura',
    }


@register.inclusion_tag('cacao/_spark.html')
def spark(lecturas, ahora, color):
    g = reglas.geometria_grafico(lecturas, 'hr', 999, reglas.dominio_de(lecturas, ahora))
    return {'line': g['line'], 'color': color}


@register.inclusion_tag('cacao/_eventos.html')
def lista_eventos(eventos, vacio):
    return {'eventos': eventos, 'vacio': vacio}
