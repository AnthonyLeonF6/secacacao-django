// SECACACAO: comportamiento de las pantallas (avisos, confirmaciones, ajustes, simulador y Bluetooth).
(function () {
  var app = document.getElementById('app');
  if (!app) return;
  var csrf = function () { var m = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/); return m ? decodeURIComponent(m[1]) : ''; };
  var post = function (url, cuerpo) {
    return fetch(url, { method: 'POST', credentials: 'same-origin', keepalive: true, headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf() }, body: JSON.stringify(cuerpo || {}) })
      .then(function (r) { return r.json().then(function (j) { j.status = r.status; return j; }); });
  };
  var avisar = function (texto) {
    var t = document.createElement('div');
    t.className = 'toast'; t.setAttribute('role', 'status'); t.textContent = texto;
    app.appendChild(t);
    setTimeout(function () { t.remove(); }, 2800);
  };

  // Mensajes del servidor: se muestran un momento y desaparecen
  document.querySelectorAll('[data-toast]').forEach(function (t) {
    if (t.getAttribute('data-nivel') === 'error') t.setAttribute('role', 'alert');
    setTimeout(function () { t.remove(); }, 3500);
  });

  // Sin internet
  var banner = document.getElementById('banner-offline');
  var estadoRed = function () { if (banner) banner.hidden = navigator.onLine; };
  window.addEventListener('online', estadoRed); window.addEventListener('offline', estadoRed); estadoRed();

  // Notificación del navegador cuando llega una alerta nueva (si está activado el aviso)
  var notificar = function (alertas) {
    if (app.getAttribute('data-aviso') !== '1' || !alertas || !alertas.length) return;
    alertas.forEach(function (a) {
      avisar('Alerta del lote ' + a.lote + ': ' + a.titulo);
      if ('Notification' in window && Notification.permission === 'granted') {
        try { new Notification('SECACACAO · Lote ' + a.lote, { body: a.titulo + ' · ' + a.valor }); } catch (e) { /* algunos móviles exigen service worker */ }
      }
    });
  };

  // Confirmar antes de registrar una revisión (RNF-08)
  var dlg = document.getElementById('dlg');
  if (dlg) {
    var form = document.getElementById('dlg-form');
    var cerrar = function () { dlg.hidden = true; if (dlg._origen) dlg._origen.focus(); };
    document.querySelectorAll('[data-confirmar]').forEach(function (b) {
      b.addEventListener('click', function () {
        dlg._origen = b;
        form.setAttribute('action', b.getAttribute('data-accion'));
        document.getElementById('dlg-lote').textContent = b.getAttribute('data-lote');
        dlg.hidden = false;
        document.getElementById('dlg-cancelar').focus();
      });
    });
    document.getElementById('dlg-cancelar').addEventListener('click', cerrar);
    dlg.addEventListener('click', function (e) { if (e.target === dlg) cerrar(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !dlg.hidden) cerrar(); });
  }

  // Historial: cambiar la fecha recarga la página
  document.querySelectorAll('[data-autoenviar]').forEach(function (i) {
    i.addEventListener('change', function () { if (i.value) i.form.submit(); });
  });

  // Configuración: límites e interruptores se guardan al instante
  var urlAjustes = app.getAttribute('data-url-ajustes');
  var guardarAjuste = function (campo, valor) {
    var o = {}; o[campo] = valor;
    return post(urlAjustes, o).then(function (r) { if (!r.ok) avisar(r.error || 'No se pudo guardar el cambio.'); return r; })
      .catch(function () { avisar('Sin conexión: el cambio no se guardó.'); });
  };
  document.querySelectorAll('input[data-ajuste]').forEach(function (r) {
    var etiqueta = document.getElementById(r.getAttribute('data-valor'));
    var t;
    r.addEventListener('input', function () {
      if (etiqueta) etiqueta.textContent = r.value;
      clearTimeout(t);
      t = setTimeout(function () { guardarAjuste(r.getAttribute('data-ajuste'), Number(r.value)); }, 250);
    });
  });
  document.querySelectorAll('button[data-ajuste]').forEach(function (b) {
    b.addEventListener('click', function () {
      var nuevo = b.getAttribute('aria-checked') !== 'true';
      b.setAttribute('aria-checked', String(nuevo));
      guardarAjuste(b.getAttribute('data-ajuste'), nuevo);
      if (b.hasAttribute('data-notificar') && nuevo && 'Notification' in window && Notification.permission === 'default') {
        Notification.requestPermission().then(function (p) { if (p !== 'granted') avisar('Permite las notificaciones del navegador para recibir avisos'); });
      }
    });
  });

  // Registrar lote: «Buscar sensores» y sensor real por Bluetooth
  var buscar = document.getElementById('btn-buscar');
  if (buscar) {
    var lista = document.getElementById('lista-sensores');
    var msg = document.getElementById('msg-buscar');
    buscar.addEventListener('click', function () {
      var txt = buscar.querySelector('span');
      buscar.disabled = true; txt.textContent = 'Buscando…';
      setTimeout(function () { buscar.disabled = false; txt.textContent = 'Buscar sensores'; lista.hidden = false; msg.hidden = true; }, 900);
    });
    var real = document.getElementById('btn-ble-real');
    if (window.SecaBluetooth.disponible()) {
      real.hidden = false;
      real.addEventListener('click', function () {
        window.SecaBluetooth.elegir().then(function (dev) {
          return post(app.getAttribute('data-url-ble'), { ble_id: dev.id });
        }).then(function (r) {
          if (!r.ok) return avisar(r.error || 'No se pudo registrar el sensor.');
          var f = document.querySelector('form'); // conserva lo escrito: se recarga con el sensor elegido
          var datos = new URLSearchParams(new FormData(f)); datos.delete('csrfmiddlewaretoken');
          datos.set('sensor', r.id); datos.set('buscar', '1');
          location.href = location.pathname + '?' + datos.toString();
        }).catch(function (e) {
          var m = String(e && e.message || '').toLowerCase();
          if (m.indexOf('cancel') < 0 && m.indexOf('chosen') < 0) avisar(e.message);
        });
      });
    }
  }

  // Lote con sensor real: recibir lecturas por Bluetooth y enviarlas a la cuenta (una cada 30 s)
  var ultimoEnvio = 0;
  document.querySelectorAll('[data-ble-conectar]').forEach(function (b) {
    b.addEventListener('click', function () {
      var sensorId = b.getAttribute('data-ble-conectar');
      var estado = document.getElementById('ble-estado');
      var pon = function (t) { if (estado) estado.textContent = t; };
      window.SecaBluetooth.elegir().then(function (dev) {
        pon('Conectando…');
        return window.SecaBluetooth.conectar(sensorId, dev, {
          onLectura: function (l) {
            var ahora = Date.now();
            if (ahora - ultimoEnvio < 30000) return;
            ultimoEnvio = ahora;
            post(app.getAttribute('data-url-lectura'), { sensor: Number(sensorId), temperatura: l.temperatura, humedad: l.humedad, bateria: l.bateria })
              .then(function (r) { if (r.ok) { pon('Conectado · última lectura enviada ' + new Date().toLocaleTimeString('es-EC', { hour: 'numeric', minute: '2-digit' })); notificar(r.alertas); } });
          },
          onEstado: function (e) { pon(e === 'conectado' ? 'Conectado. Esperando lecturas…' : 'Sensor desconectado'); },
        });
      }).catch(function (e) {
        var m = String(e && e.message || '').toLowerCase();
        if (m.indexOf('cancel') < 0 && m.indexOf('chosen') < 0) pon(e.message || 'No se pudo conectar el sensor.');
      });
    });
  });

  // Panel y detalle de lote: se actualizan solos cada minuto; con sensores simulados se pide la lectura nueva
  if (app.getAttribute('data-refrescar') === '1') {
    var simular = app.getAttribute('data-sim') === '1';
    var conBle = document.querySelector('[data-ble-conectar]') && window.SecaBluetooth.disponible();
    setInterval(function () {
      if (document.hidden || !navigator.onLine) return;
      var recargar = function () { if (!conBle) location.reload(); }; // con Bluetooth activo no se recarga para no cortar la conexión
      if (simular) {
        post(app.getAttribute('data-url-simular')).then(function (r) { notificar(r.alertas); setTimeout(recargar, r.alertas && r.alertas.length ? 1500 : 0); }).catch(function () {});
      } else {
        recargar();
      }
    }, 60000);
  }
})();


// H1: los formularios de la app también muestran «Guardando…» y no se pueden enviar dos veces.
document.addEventListener('submit', function (e) {
  var f = e.target, b = e.submitter;
  if (!b || e.defaultPrevented || f.method !== 'post') return;
  setTimeout(function () { b.disabled = true; b.setAttribute('aria-busy', 'true'); }, 0);
});
