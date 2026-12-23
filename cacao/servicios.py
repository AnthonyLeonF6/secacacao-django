"""Lógica de negocio: alta de cuenta, alertas, demostración y sensores simulados."""
import random
from datetime import datetime, timedelta, timezone

from django.db import IntegrityError, transaction
from django.utils import timezone as dj_tz

from .models import Ajustes, Alerta, Area, Lectura, Lote, Perfil, Sensor
from .tiempo import MIN, ms

AREAS_INICIALES = ['Patio 1', 'Marquesina', 'Tendal elevado']
SENSORES_INICIALES = [('S-01', 82), ('S-02', 76), ('S-03', 64), ('S-04', 90), ('S-05', 74)]
INTERVALO_SIM_S = 100  # se inserta una lectura simulada si pasaron más de ~2 min


@transaction.atomic
def fijar_rol(user, rol):
    """Cambia el rol y mantiene sincronizado el acceso al sitio de administración de Django."""
    es_admin = rol == Perfil.ADMIN
    Perfil.objects.filter(user=user).update(rol=rol)
    user.is_staff = user.is_superuser = es_admin
    user.save(update_fields=['is_staff', 'is_superuser'])


def preparar_cuenta(user, finca, usuario, rol=Perfil.PRODUCTOR):
    """Equivale al disparador de Supabase: perfil, ajustes, 3 áreas y 5 sensores iniciales."""
    Perfil.objects.create(user=user, finca=finca, usuario=usuario, rol=rol)
    Ajustes.objects.create(user=user)
    for n in AREAS_INICIALES:
        Area.objects.create(user=user, nombre=n)
    for codigo, bat in SENSORES_INICIALES:
        Sensor.objects.create(user=user, codigo=codigo, bateria=bat)


# ---------------------------------------------------------------------------
# Alertas (Tabla III)
# ---------------------------------------------------------------------------
def evaluar_lectura(lectura):
    """HR >= límite o T >= límite genera una alerta, sin repetirla mientras haya una pendiente
    ni durante 60 min si ya estaba en riesgo por el mismo motivo. Devuelve la alerta nueva o None."""
    lote = lectura.lote
    a = lote.user.ajustes
    if lectura.humedad >= a.limite_hr:
        tipo, valor, limite = 'humedad', lectura.humedad, a.limite_hr
    elif lectura.temperatura >= a.limite_t:
        tipo, valor, limite = 'temperatura', lectura.temperatura, a.limite_t
    else:
        return None

    prev = lote.lecturas.filter(tomada_en__lt=lectura.tomada_en).order_by('-tomada_en').first()
    if prev and ((tipo == 'humedad' and prev.humedad >= a.limite_hr) or (tipo == 'temperatura' and prev.temperatura >= a.limite_t)):
        if Alerta.objects.filter(lote=lote, tipo=tipo, creada_en__gt=lectura.tomada_en - timedelta(minutes=60)).exists():
            return None
    if Alerta.objects.filter(lote=lote, tipo=tipo, revisada_en__isnull=True).exists():
        return None
    return Alerta.objects.create(user=lote.user, lote=lote, tipo=tipo, valor=valor, limite=limite, creada_en=lectura.tomada_en)


def registrar_lectura(lote, temperatura, humedad, tomada_en=None):
    """Guarda una lectura (ignora duplicados exactos) y evalúa alertas. Devuelve (lectura|None, alerta|None)."""
    tomada_en = (tomada_en or dj_tz.now()).replace(microsecond=0)
    try:
        with transaction.atomic():
            lec = Lectura.objects.create(lote=lote, tomada_en=tomada_en, temperatura=round(float(temperatura), 1), humedad=round(float(humedad), 1))
    except IntegrityError:
        return None, None
    return lec, evaluar_lectura(lec)


# ---------------------------------------------------------------------------
# Simulador (el documento indica datos simulados en esta etapa)
# ---------------------------------------------------------------------------
def _lim(v, a, b):
    return max(a, min(b, v))


def simular(user):
    """Una lectura nueva para cada lote con sensor simulado y conectado. Devuelve las alertas creadas."""
    if not user.ajustes.simulacion:
        return []
    nuevas = []
    ahora = dj_tz.now()
    for lote in user.lotes.select_related('sensor'):
        s = lote.sensor
        if not s.simulado or s.pausado:
            continue
        ultima = lote.lecturas.order_by('-tomada_en').first()
        if ultima and (ahora - ultima.tomada_en).total_seconds() < INTERVALO_SIM_S:
            continue
        hr0, t0 = (ultima.humedad, ultima.temperatura) if ultima else (60, 30)
        hr = round(_lim(hr0 + (random.random() - .5) * 1.4, 35, 95), 1)
        t = round(_lim(t0 + (random.random() - .5) * .8, 15, 50), 1)
        _, alerta = registrar_lectura(lote, t, hr, ahora)
        if alerta:
            nuevas.append(alerta)
    return nuevas


# ---------------------------------------------------------------------------
# Datos de demostración (equivale a cargar_demo() del esquema de Supabase)
# ---------------------------------------------------------------------------
def _demo_lote(user, codigo, area, sensor, dias, hr, t, hueco=None, salto=False):
    base = dj_tz.now().replace(second=0, microsecond=0) - timedelta(minutes=200)
    hoy_ec = (datetime.now(timezone.utc) - timedelta(hours=5)).date()
    lote = Lote.objects.create(
        user=user, codigo=codigo, area=Area.objects.get(user=user, nombre=area),
        sensor=Sensor.objects.get(user=user, codigo=sensor), fecha_inicio=hoy_ec - timedelta(days=dias),
    )
    filas = []
    for o in range(0, 201, 5):
        if hueco and hueco[0] < o < hueco[1]:
            continue
        k, f = o // 20, (o % 20) / 20
        temp = round(t[k] * (1 - f) + t[min(k + 1, 10)] * f, 1)
        hum = hr[9] if (salto and 185 <= o <= 195) else hr[k] * (1 - f) + hr[min(k + 1, 10)] * f
        filas.append(Lectura(lote=lote, tomada_en=base + timedelta(minutes=o), temperatura=temp, humedad=round(hum, 1)))
    Lectura.objects.bulk_create(filas)
    return lote


@transaction.atomic
def cargar_demo(user):
    if user.lotes.exists():
        raise ValueError('Ya tienes lotes registrados. La demostración solo se carga en cuentas sin lotes.')
    _demo_lote(user, 'C-01', 'Patio 1', 'S-02', 5, [55, 56, 56, 57, 57, 57, 58, 58, 58, 58, 58], [30, 30, 31, 31, 32, 32, 32, 32, 32, 32, 32])
    c2 = _demo_lote(user, 'C-02', 'Marquesina', 'S-01', 3, [58, 59, 61, 62, 64, 66, 67, 70, 72, 74, 82], [33, 33, 32, 32, 31, 30, 30, 29, 28, 27, 26], hueco=(80, 120), salto=True)
    c3 = _demo_lote(user, 'C-03', 'Tendal elevado', 'S-03', 2, [60, 60, 61, 61, 61, 61, 61, 60, 61, 61, 61], [33, 33, 34, 34, 34, 34, 34, 34, 34, 34, 34], hueco=(40, 100))
    # Las lecturas del lote de demostración se cargaron en bloque: se generan las alertas como si hubieran llegado en vivo.
    for lote in (c2, c3):
        for lec in lote.lecturas.order_by('tomada_en'):
            evaluar_lectura(lec)
    # Una alerta ya atendida ayer, para que «Atendidas» no salga vacío
    ayer = dj_tz.now() - timedelta(days=1)
    Alerta.objects.create(user=user, lote=c3, tipo='humedad', valor=77, limite=75, creada_en=ayer,
                          revisada_en=ayer + timedelta(minutes=15), revisada_por=user.perfil.usuario)
