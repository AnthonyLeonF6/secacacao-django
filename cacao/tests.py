import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import reglas, servicios
from .models import Alerta, Area, Lectura, Lote, Sensor
from .tiempo import MIN, hhmm, num

User = get_user_model()
DATOS = {'finca': 'Finca El Ceibo', 'usuario': 'productor01', 'correo': 'prod@correo.com', 'clave': 'cacao2026', 'clave2': 'cacao2026'}


def crear_activo(usuario='ana', correo='ana@correo.com', clave='cacao2026'):
    u = User.objects.create_user(username=usuario, email=correo, password=clave)
    servicios.preparar_cuenta(u, 'Finca ' + usuario, usuario)
    return u


class ReglasTests(TestCase):
    LIM = {'hr': 75, 't': 45}

    def test_estados(self):
        ahora = 10_000_000
        self.assertEqual(reglas.estado_lote({'ms': ahora - MIN, 'hr': 60, 't': 30}, ahora, self.LIM)[0], 'ok')
        self.assertEqual(reglas.estado_lote({'ms': ahora - MIN, 'hr': 75, 't': 30}, ahora, self.LIM), ('riesgo', 'humedad'))
        self.assertEqual(reglas.estado_lote({'ms': ahora - MIN, 'hr': 60, 't': 45}, ahora, self.LIM), ('riesgo', 'temperatura'))
        self.assertEqual(reglas.estado_lote({'ms': ahora - 6 * MIN, 'hr': 90, 't': 50}, ahora, self.LIM)[0], 'off')
        self.assertEqual(reglas.estado_lote(None, ahora, self.LIM)[0], 'off')
        self.assertEqual(reglas.estado_lote({'ms': ahora, 'hr': 60, 't': 30}, ahora, self.LIM, pausado=True)[0], 'off')

    def test_momentos(self):
        base = 1_000_000_000_000
        lecs = [{'ms': base + i * 5 * MIN, 'hr': 60, 't': 30} for i in range(4)]
        lecs += [{'ms': base + 50 * MIN, 'hr': 61, 't': 30}, {'ms': base + 55 * MIN, 'hr': 70, 't': 30}]
        tipos = [e['tipo'] for e in reglas.momentos_inusuales(lecs)]
        self.assertIn('hueco', tipos)
        self.assertIn('salto', tipos)

    def test_formatos(self):
        self.assertEqual(num(32.4), '32,4')
        self.assertEqual(num(58.0), '58')
        self.assertEqual(num(None), '—')
        from datetime import datetime, timezone as tz
        self.assertEqual(hhmm(int(datetime(2026, 12, 16, 15, 5, tzinfo=tz.utc).timestamp() * 1000)), '10:05')  # UTC-5


class RegistroYCorreoTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_flujo_completo_con_confirmacion(self):
        r = self.client.post(reverse('crear_cuenta'), DATOS)
        self.assertContains(r, 'Revisa tu correo')
        u = User.objects.get(email='prod@correo.com')
        self.assertFalse(u.is_active)
        self.assertEqual(len(mail.outbox), 1)
        enlace = re.search(r'http://[^\s]+/confirmar/[^\s]+', mail.outbox[0].body).group(0)
        # antes de confirmar no deja entrar y ofrece reenviar
        r = self.client.post(reverse('ingresar'), {'correo': 'prod@correo.com', 'clave': 'cacao2026'})
        self.assertContains(r, 'Aún no confirmaste tu correo')
        self.assertContains(r, 'Reenviar correo de confirmación')
        # confirmar
        r = self.client.get(enlace.replace('http://localhost:8000', ''), follow=True)
        self.assertContains(r, 'Correo verificado')
        u.refresh_from_db()
        self.assertTrue(u.is_active)
        # el enlace es de un solo uso
        r = self.client.get(enlace.replace('http://localhost:8000', ''), follow=True)
        self.assertContains(r, 'venció o ya se usó')
        # ahora sí entra, y el perfil, las áreas y los sensores existen
        r = self.client.post(reverse('ingresar'), {'correo': 'PROD@correo.com', 'clave': 'cacao2026'}, follow=True)
        self.assertContains(r, 'Panel de secado')
        self.assertContains(r, 'Finca El Ceibo')
        self.assertEqual(Area.objects.filter(user=u).count(), 3)
        self.assertEqual(Sensor.objects.filter(user=u).count(), 5)

    def test_validaciones_de_registro(self):
        r = self.client.post(reverse('crear_cuenta'), {})
        for t in ('Escribe el nombre de tu finca.', 'El usuario necesita al menos 3 caracteres.', 'Escribe tu correo electrónico.', 'La contraseña necesita al menos 8 caracteres.'):
            self.assertContains(r, t)
        r = self.client.post(reverse('crear_cuenta'), {**DATOS, 'clave2': 'otra'})
        self.assertContains(r, 'Las contraseñas no coinciden.')
        r = self.client.post(reverse('crear_cuenta'), {**DATOS, 'correo': 'mal'})
        self.assertContains(r, 'correo válido')
        self.assertEqual(User.objects.count(), 0)

    def test_usuario_y_correo_repetidos(self):
        crear_activo('productor01', 'otro@correo.com')
        r = self.client.post(reverse('crear_cuenta'), DATOS)
        self.assertContains(r, 'Ese usuario ya existe')
        r = self.client.post(reverse('crear_cuenta'), {**DATOS, 'usuario': 'nuevo', 'correo': 'OTRO@correo.com'})
        self.assertContains(r, 'ya tiene una cuenta')
        self.assertTrue(self.client.get(reverse('usuario_disponible') + '?u=nuevo').json()['disponible'])
        self.assertFalse(self.client.get(reverse('usuario_disponible') + '?u=PRODUCTOR01').json()['disponible'])

    def test_credenciales_incorrectas(self):
        crear_activo()
        r = self.client.post(reverse('ingresar'), {'correo': 'ana@correo.com', 'clave': 'mala'})
        self.assertContains(r, 'Correo o contraseña incorrectos')
        r = self.client.post(reverse('ingresar'), {})
        self.assertContains(r, 'Escribe tu correo y tu contraseña.')

    def test_reenvio_limitado_a_uno_por_minuto(self):
        self.client.post(reverse('crear_cuenta'), DATOS)  # 1.er correo
        r = self.client.post(reverse('reenviar_confirmacion'), {'correo': 'prod@correo.com', 'volver': 'revisa'})
        self.assertContains(r, 'Espera un minuto')
        self.assertEqual(len(mail.outbox), 1)
        cache.clear()
        r = self.client.post(reverse('reenviar_confirmacion'), {'correo': 'prod@correo.com', 'volver': 'revisa'})
        self.assertContains(r, 'Listo, te enviamos otro correo.')
        self.assertEqual(len(mail.outbox), 2)

    def test_restablecer_contrasena(self):
        crear_activo()
        r = self.client.post(reverse('restablecer_pedir'), {'correo': 'ana@correo.com'}, follow=True)
        self.assertContains(r, 'Si ese correo tiene una cuenta')
        self.assertEqual(len(mail.outbox), 1)
        enlace = re.search(r'/restablecer/[^\s]+/', mail.outbox[0].body).group(0)
        r = self.client.post(enlace, {'clave': '123', 'clave2': '123'})
        self.assertContains(r, 'al menos 8 caracteres')
        r = self.client.post(enlace, {'clave': 'nueva-clave', 'clave2': 'nueva-clave'}, follow=True)
        self.assertContains(r, 'Contraseña actualizada')
        r = self.client.post(reverse('ingresar'), {'correo': 'ana@correo.com', 'clave': 'nueva-clave'}, follow=True)
        self.assertContains(r, 'Panel de secado')
        # el correo no revela si existe la cuenta
        cache.clear()
        r = self.client.post(reverse('restablecer_pedir'), {'correo': 'nadie@correo.com'}, follow=True)
        self.assertContains(r, 'Si ese correo tiene una cuenta')

    def test_rutas_protegidas(self):
        for nombre in ('panel', 'alertas', 'historial', 'registrar_lote', 'configuracion', 'ayuda'):
            r = self.client.get(reverse(nombre))
            self.assertEqual(r.status_code, 302)
            self.assertIn('/ingresar/', r['Location'])
        r = self.client.post(reverse('api_simular'))
        self.assertEqual(r.status_code, 302)


class AlertasTests(TestCase):
    def setUp(self):
        self.u = crear_activo()
        servicios.cargar_demo(self.u)

    def test_demo(self):
        self.assertEqual(Lote.objects.filter(user=self.u).count(), 3)
        pend = Alerta.objects.filter(user=self.u, revisada_en__isnull=True)
        self.assertEqual([(a.lote.codigo, a.tipo, a.valor) for a in pend], [('C-02', 'humedad', 82.0)])
        self.assertEqual(Alerta.objects.filter(user=self.u, revisada_en__isnull=False).count(), 1)
        with self.assertRaises(ValueError):
            servicios.cargar_demo(self.u)

    def test_no_repite_alerta_pendiente_y_si_tras_revisar_con_lectura_nueva_en_riesgo(self):
        c2 = Lote.objects.get(user=self.u, codigo='C-02')
        _, a = servicios.registrar_lectura(c2, 26, 83, timezone.now() + timedelta(minutes=5))
        self.assertIsNone(a)  # ya hay una pendiente del mismo tipo
        # temperatura: otro tipo, sí genera
        _, a = servicios.registrar_lectura(c2, 46, 60, timezone.now() + timedelta(minutes=6))
        self.assertEqual(a.tipo, 'temperatura')

    def test_lectura_duplicada_se_ignora(self):
        c1 = Lote.objects.get(user=self.u, codigo='C-01')
        t = timezone.now() + timedelta(minutes=30)
        self.assertIsNotNone(servicios.registrar_lectura(c1, 30, 60, t)[0])
        self.assertIsNone(servicios.registrar_lectura(c1, 30, 60, t)[0])

    def test_limites_personalizados(self):
        aj = self.u.ajustes
        aj.limite_hr = 60
        aj.save()
        c1 = Lote.objects.get(user=self.u, codigo='C-01')
        _, a = servicios.registrar_lectura(c1, 30, 61, timezone.now() + timedelta(minutes=10))
        self.assertEqual((a.tipo, a.limite), ('humedad', 60))


class PantallasTests(TestCase):
    def setUp(self):
        self.u = crear_activo()
        self.client.force_login(self.u)

    def test_panel_vacio_y_demo(self):
        r = self.client.get(reverse('panel'))
        self.assertContains(r, 'Aún no tienes lotes')
        r = self.client.post(reverse('cargar_demo'), follow=True)
        self.assertContains(r, 'Datos de demostración cargados')
        self.assertContains(r, 'Abrir el lote C-02')
        self.assertContains(r, 'Humedad ambiental elevada')
        self.assertContains(r, '82 % HR')
        r = self.client.post(reverse('cargar_demo'), follow=True)
        self.assertContains(r, 'Ya tienes lotes registrados')

    def test_todas_las_pantallas_con_datos(self):
        servicios.cargar_demo(self.u)
        for url in (reverse('panel'), reverse('lote', args=['C-02']), reverse('lote', args=['c-01']), reverse('lote', args=['C-03']),
                    reverse('alertas'), reverse('alertas') + '?tab=done', reverse('historial'), reverse('historial') + '?lote=C-03&metrica=t',
                    reverse('historial') + '?fecha=2026-01-01', reverse('historial') + '?fecha=basura', reverse('registrar_lote'),
                    reverse('configuracion'), reverse('ayuda')):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
        r = self.client.get(reverse('lote', args=['C-02']))
        self.assertContains(r, 'Riesgo ambiental')
        # «hoy» empieza a las 00:00 de Ecuador: de madrugada el demo (200 min) cae en parte en el día anterior
        if timezone.localtime().hour >= 4:
            self.assertContains(r, 'Salto brusco de humedad')
            self.assertContains(r, 'Sin lectura del sensor')
        self.assertEqual(self.client.get(reverse('lote', args=['NOEXISTE'])).status_code, 404)
        r = self.client.get(reverse('historial') + '?fecha=2026-01-01')
        self.assertContains(r, 'Sin lecturas guardadas el 01/01/2026')

    def test_revisar_alerta(self):
        servicios.cargar_demo(self.u)
        a = Alerta.objects.get(user=self.u, revisada_en__isnull=True)
        r = self.client.post(reverse('revisar_alerta', args=[a.pk]), follow=True)
        self.assertContains(r, 'Revisión del lote C-02 registrada')
        a.refresh_from_db()
        self.assertEqual(a.revisada_por, 'ana')
        self.assertContains(self.client.get(reverse('alertas') + '?tab=done'), 'Revisada hoy')

    def test_registrar_lote(self):
        r = self.client.post(reverse('registrar_lote'), {})
        for t in ('Escribe un código para el lote.', 'Busca y elige un sensor disponible.'):
            self.assertContains(r, t)
        s = Sensor.objects.get(user=self.u, codigo='S-04')
        area = Area.objects.filter(user=self.u).first()
        r = self.client.post(reverse('registrar_lote'), {'codigo': 'c-04', 'fecha': timezone.localdate().isoformat(), 'area': area.pk, 'sensor': s.pk}, follow=True)
        self.assertContains(r, 'Lote C-04 guardado')
        r = self.client.post(reverse('registrar_lote'), {'codigo': 'C-04', 'fecha': timezone.localdate().isoformat(), 'area': area.pk, 'sensor': s.pk})
        self.assertContains(r, 'Ya existe un lote con el código C-04')
        r = self.client.post(reverse('registrar_lote'), {'codigo': 'C-05', 'fecha': timezone.localdate().isoformat(), 'area': area.pk, 'sensor': s.pk})
        self.assertContains(r, 'ya está en uso')
        r = self.client.post(reverse('registrar_lote'), {'codigo': 'C/05', 'fecha': '2026-01-01', 'area': area.pk, 'sensor': s.pk})
        self.assertContains(r, 'solo letras')

    def test_configuracion(self):
        servicios.cargar_demo(self.u)
        self.client.post(reverse('guardar_finca'), {'finca': 'Finca La Esperanza'})
        self.u.perfil.refresh_from_db()
        self.assertEqual(self.u.perfil.finca, 'Finca La Esperanza')
        r = self.client.post(reverse('agregar_area'), {'nombre': 'Secadora solar'}, follow=True)
        self.assertContains(r, 'Área «Secadora solar» agregada')
        r = self.client.post(reverse('agregar_area'), {'nombre': 'patio 1'}, follow=True)
        self.assertContains(r, 'Esa área ya existe.')
        usada = Area.objects.get(user=self.u, nombre='Patio 1')
        r = self.client.post(reverse('quitar_area', args=[usada.pk]), follow=True)
        self.assertContains(r, 'No se puede quitar un área que tiene lotes.')
        libre = Area.objects.get(user=self.u, nombre='Secadora solar')
        r = self.client.post(reverse('quitar_area', args=[libre.pk]), follow=True)
        self.assertContains(r, 'eliminada')
        # ajustes por la API
        r = self.client.post(reverse('api_ajustes'), '{"limite_hr": 95, "limite_t": 30, "simulacion": false}', content_type='application/json')
        self.assertEqual(r.json()['limite_hr'], 90)
        self.assertEqual(r.json()['limite_t'], 35)
        self.u.ajustes.refresh_from_db()
        self.assertFalse(self.u.ajustes.simulacion)
        self.client.post(reverse('restablecer_limites'))
        self.u.ajustes.refresh_from_db()
        self.assertEqual((self.u.ajustes.limite_hr, self.u.ajustes.limite_t), (75, 45))

    def test_perdida_de_senal_demo(self):
        servicios.cargar_demo(self.u)
        s = Sensor.objects.get(user=self.u, codigo='S-03')  # sensor del último lote
        self.client.post(reverse('alternar_pausa', args=[s.pk]))
        r = self.client.get(reverse('panel'))
        self.assertContains(r, 'SIN CONEXIÓN')
        self.assertContains(r, 'Bluetooth: 1 sensor sin conexión')
        r = self.client.post(reverse('reconectar_sensor', args=['C-03']), follow=True)
        self.assertContains(r, 'Sensor reconectado')

    def test_simulador(self):
        servicios.cargar_demo(self.u)
        Lectura.objects.filter(lote__user=self.u).delete()
        for lt in Lote.objects.filter(user=self.u):
            Lectura.objects.create(lote=lt, tomada_en=timezone.now() - timedelta(minutes=30), temperatura=30, humedad=60)
        antes = Lectura.objects.filter(lote__user=self.u).count()
        r = self.client.post(reverse('api_simular'))
        self.assertTrue(r.json()['ok'])
        self.assertEqual(Lectura.objects.filter(lote__user=self.u).count(), antes + 3)
        self.client.post(reverse('api_simular'))  # demasiado pronto: no repite
        self.assertEqual(Lectura.objects.filter(lote__user=self.u).count(), antes + 3)

    def test_lectura_bluetooth(self):
        r = self.client.post(reverse('api_sensor_ble'), '{"ble_id": "abc123"}', content_type='application/json')
        sid = r.json()['id']
        area = Area.objects.filter(user=self.u).first()
        Lote.objects.create(user=self.u, codigo='R-01', area=area, sensor_id=sid, fecha_inicio=timezone.localdate())
        r = self.client.post(reverse('api_lectura'), '{"sensor": %d, "temperatura": 31.2, "humedad": 80, "bateria": 70}' % sid, content_type='application/json')
        self.assertEqual(r.json()['alertas'][0]['lote'], 'R-01')
        self.assertEqual(Sensor.objects.get(pk=sid).bateria, 70)
        r = self.client.post(reverse('api_lectura'), '{"sensor": %d, "temperatura": 500, "humedad": 80}' % sid, content_type='application/json')
        self.assertEqual(r.status_code, 400)


class AislamientoTests(TestCase):
    def test_un_usuario_no_ve_ni_toca_lo_de_otro(self):
        a = crear_activo('ana', 'ana@correo.com')
        b = crear_activo('beto', 'beto@correo.com')
        servicios.cargar_demo(a)
        alerta = Alerta.objects.filter(user=a, revisada_en__isnull=True).first()
        sensor_a = Sensor.objects.get(user=a, codigo='S-04')
        area_a = Area.objects.filter(user=a).first()
        self.client.force_login(b)
        self.assertContains(self.client.get(reverse('panel')), 'Aún no tienes lotes')
        self.assertEqual(self.client.get(reverse('lote', args=['C-02'])).status_code, 404)
        self.assertEqual(self.client.post(reverse('revisar_alerta', args=[alerta.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('quitar_area', args=[area_a.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('alternar_pausa', args=[sensor_a.pk])).status_code, 404)
        r = self.client.post(reverse('api_lectura'), '{"sensor": %d, "temperatura": 30, "humedad": 60}' % sensor_a.pk, content_type='application/json')
        self.assertEqual(r.status_code, 400)
        # no puede registrar un lote con el sensor ni el área de otro
        r = self.client.post(reverse('registrar_lote'), {'codigo': 'X-1', 'fecha': '2026-01-01', 'area': area_a.pk, 'sensor': sensor_a.pk})
        self.assertContains(r, 'Elige un área')
        self.assertEqual(Lote.objects.filter(user=b).count(), 0)


class SeguridadTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_bloqueo_tras_5_fallos(self):
        crear_activo()
        for _ in range(5):
            self.client.post(reverse('ingresar'), {'correo': 'ana@correo.com', 'clave': 'mala'})
        r = self.client.post(reverse('ingresar'), {'correo': 'ana@correo.com', 'clave': 'cacao2026'})
        self.assertContains(r, 'Demasiados intentos')

    def test_next_externo_no_redirige_fuera(self):
        crear_activo()
        for malo in ('https://malo.com', '//malo.com', '/\\malo.com'):
            cache.clear()
            r = self.client.post(reverse('ingresar') + '?next=' + malo, {'correo': 'ana@correo.com', 'clave': 'cacao2026'})
            self.assertEqual(r.status_code, 302)
            self.assertEqual(r['Location'], reverse('panel'), malo)
            self.client.logout()

    def test_clave_debil_o_comun_rechazada(self):
        for clave, texto in (('abc1234', '8 caracteres'), ('7391846205', 'solo números'), ('12345678', 'muy común')):
            r = self.client.post(reverse('crear_cuenta'), {**DATOS, 'clave': clave, 'clave2': clave})
            self.assertContains(r, texto)

    def test_cabeceras(self):
        r = self.client.get(reverse('ingresar'))
        self.assertIn("script-src 'self'", r['Content-Security-Policy'])
        self.assertEqual(r['X-Frame-Options'], 'DENY')
        self.assertEqual(r['X-Content-Type-Options'], 'nosniff')

    def test_panel_exige_sesion(self):
        r = self.client.get(reverse('panel'))
        self.assertEqual(r.status_code, 302)
        self.assertIn('/ingresar', r['Location'])


class RolesTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = crear_activo('jefe', 'jefe@correo.com')
        servicios.fijar_rol(self.admin, 'admin')
        self.normal = crear_activo('ana', 'ana@correo.com')

    def entrar(self, correo, clave='cacao2026'):
        self.client.post(reverse('ingresar'), {'correo': correo, 'clave': clave})

    def test_registro_siempre_crea_usuario_normal(self):
        r = self.client.post(reverse('crear_cuenta'), {**DATOS, 'rol': 'admin', 'is_staff': 'on'})
        self.assertEqual(r.status_code, 200)
        u = User.objects.get(email='prod@correo.com')
        self.assertEqual(u.perfil.rol, 'productor')
        self.assertFalse(u.is_staff)

    def test_usuario_normal_no_ve_ni_entra_a_administracion(self):
        self.entrar('ana@correo.com')
        self.assertNotContains(self.client.get(reverse('panel')), 'Administración</a>')
        self.assertEqual(self.client.get(reverse('administracion')).status_code, 403)
        r = self.client.post(reverse('admin_rol', args=[self.normal.pk]))
        self.assertEqual(r.status_code, 403)
        self.normal.perfil.refresh_from_db()
        self.assertEqual(self.normal.perfil.rol, 'productor')

    def test_anonimo_va_a_ingresar(self):
        r = self.client.get(reverse('administracion'))
        self.assertEqual(r.status_code, 302)
        self.assertIn('/ingresar', r['Location'])

    def test_admin_ve_panel_y_gestiona(self):
        self.entrar('jefe@correo.com')
        r = self.client.get(reverse('administracion'))
        self.assertContains(r, 'Resumen de la plataforma')
        self.assertContains(r, 'ana@correo.com')
        self.assertContains(self.client.get(reverse('panel')), 'Administración</a>')
        self.client.post(reverse('admin_estado', args=[self.normal.pk]))
        self.normal.refresh_from_db()
        self.assertFalse(self.normal.is_active)
        self.client.post(reverse('admin_estado', args=[self.normal.pk]))
        self.client.post(reverse('admin_rol', args=[self.normal.pk]))
        self.normal.refresh_from_db()
        self.assertEqual(self.normal.perfil.rol, 'admin')
        self.assertTrue(self.normal.is_staff)

    def test_busqueda(self):
        self.entrar('jefe@correo.com')
        r = self.client.get(reverse('administracion') + '?q=ana')
        self.assertContains(r, 'ana@correo.com')
        self.assertNotContains(r, 'jefe@correo.com</td>')

    def test_no_puede_tocarse_a_si_mismo_ni_quedar_sin_admin(self):
        self.entrar('jefe@correo.com')
        self.client.post(reverse('admin_estado', args=[self.admin.pk]))
        self.client.post(reverse('admin_rol', args=[self.admin.pk]))
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertEqual(self.admin.perfil.rol, 'admin')
        r = self.client.get(reverse('admin_eliminar', args=[self.admin.pk]), follow=True)
        self.assertContains(r, 'No puedes eliminar tu propia cuenta')

    def test_eliminar_pide_confirmacion_y_borra_todo(self):
        servicios.cargar_demo(self.normal)
        self.entrar('jefe@correo.com')
        r = self.client.get(reverse('admin_eliminar', args=[self.normal.pk]))
        self.assertContains(r, 'no se puede deshacer')
        self.assertTrue(User.objects.filter(pk=self.normal.pk).exists())
        self.client.post(reverse('admin_eliminar', args=[self.normal.pk]))
        self.assertFalse(User.objects.filter(pk=self.normal.pk).exists())
        self.assertEqual(Lote.objects.filter(user_id=self.normal.pk).count(), 0)

    def test_comando_crear_admin(self):
        from django.core.management import call_command
        call_command('crear_admin', correo='nuevo@correo.com', usuario='nuevo', clave='Cacao-2026-ok')
        u = User.objects.get(email='nuevo@correo.com')
        self.assertTrue(u.is_active)
        self.assertEqual(u.perfil.rol, 'admin')
        call_command('crear_admin', correo='ana@correo.com')
        self.normal.perfil.refresh_from_db()
        self.assertEqual(self.normal.perfil.rol, 'admin')

    def test_django_admin_no_esta_en_ruta_conocida(self):
        self.assertEqual(self.client.get('/admin/').status_code, 404)


class OtrosTests(TestCase):
    def test_pagina_404_amigable(self):
        r = self.client.get('/no-existe/')
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, 'No encontramos esa página', status_code=404)

    def test_brevo_envia_por_https(self):
        from unittest import mock
        from django.core.mail import EmailMessage
        from django.test import override_settings
        from cacao.correo_brevo import BrevoBackend
        with override_settings(BREVO_API_KEY='k', DEFAULT_FROM_EMAIL='SECACACAO <a@b.com>'):
            with mock.patch('urllib.request.urlopen') as uo:
                n = BrevoBackend().send_messages([EmailMessage('Hola', 'Cuerpo', None, ['x@y.com'])])
        self.assertEqual(n, 1)
        peticion = uo.call_args[0][0]
        self.assertEqual(peticion.full_url, 'https://api.brevo.com/v3/smtp/email')
        self.assertIn(b'x@y.com', peticion.data)
        self.assertEqual(peticion.get_header('Api-key'), 'k')

    def test_etiqueta_google_solo_si_hay_id_y_csp_la_permite(self):
        from django.test import override_settings
        r = self.client.get(reverse('ingresar'))
        self.assertNotContains(r, 'etiquetas.js')
        with override_settings(GTM_ID='GTM-ABC123'):
            r = self.client.get(reverse('ingresar'))
        self.assertContains(r, 'etiquetas.js')
        self.assertIn('googletagmanager.com', r['Content-Security-Policy'])
        with override_settings(GTM_ID='<script>alert(1)</script>'):
            self.assertNotContains(self.client.get(reverse('ingresar')), 'etiquetas.js')
