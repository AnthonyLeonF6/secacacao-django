// Pantallas de acceso: mostrar/ocultar contraseña, ayuda desplegable, usuario libre y cuenta regresiva del reenvío.
(function () {
  // H1 (visibilidad del estado): al enviar un formulario se desactiva el botón y se avisa «Enviando…» (evita doble envío).
  document.querySelectorAll('form[method="post"]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      var b = e.submitter;
      if (!b || e.defaultPrevented) return;
      setTimeout(function () { b.disabled = true; b.setAttribute('aria-busy', 'true'); b.textContent = 'Enviando…'; }, 0);
    });
  });

  // H6 (reconocer en vez de recordar): requisitos de la contraseña visibles y en vivo.
  var clave = document.getElementById('s-clave');
  var reglas = document.getElementById('reglas-clave');
  if (clave && reglas) {
    var comprobar = function () {
      var v = clave.value;
      var estado = { 'largo': v.length >= 8, 'no-numero': v.length > 0 && !/^\d+$/.test(v), 'mezcla': /[A-Za-z]/.test(v) && /\d/.test(v) };
      reglas.querySelectorAll('li').forEach(function (li) {
        var ok = estado[li.getAttribute('data-regla')];
        li.classList.toggle('ok', !!ok);
        li.setAttribute('data-estado', ok ? 'Cumple' : 'Falta');
      });
    };
    clave.addEventListener('input', comprobar);
    comprobar();
  }

  document.querySelectorAll('[data-ver]').forEach(function (b) {
    b.addEventListener('click', function () {
      var ids = b.getAttribute('data-ver').split(' ');
      var campos = ids.map(function (id) { return document.getElementById(id); }).filter(Boolean);
      var ver = campos[0] && campos[0].type === 'password';
      campos.forEach(function (c) { c.type = ver ? 'text' : 'password'; });
      b.textContent = ver ? 'Ocultar' : 'Mostrar';
    });
  });

  var ayuda = document.getElementById('btn-ayuda-ingreso');
  if (ayuda) {
    ayuda.addEventListener('click', function () {
      var caja = document.getElementById('ayuda-ingreso');
      caja.hidden = !caja.hidden;
      ayuda.setAttribute('aria-expanded', String(!caja.hidden));
    });
  }

  var u = document.getElementById('s-usuario');
  var form = document.getElementById('form-cuenta');
  if (u && form) {
    var err = document.getElementById('err-usuario');
    var temporizador;
    u.addEventListener('input', function () {
      u.classList.remove('input--err');
      err.textContent = '';
      clearTimeout(temporizador);
      var v = u.value.trim();
      if (v.length < 3) return;
      temporizador = setTimeout(function () {
        fetch(form.getAttribute('data-url-usuario') + '?u=' + encodeURIComponent(v), { credentials: 'same-origin' })
          .then(function (r) { return r.json(); })
          .then(function (d) {
            if (u.value.trim() !== v) return;
            if (!d.disponible && !/\s/.test(v)) { u.classList.add('input--err'); err.textContent = 'Ese usuario ya existe. Elige otro.'; }
          })
          .catch(function () { /* sin red: el servidor lo valida al enviar */ });
      }, 400);
    });
  }

  var reenviar = document.getElementById('btn-reenviar');
  if (reenviar) {
    var resto = parseInt(reenviar.getAttribute('data-espera'), 10) || 0;
    var pintar = function () {
      if (resto > 0) { reenviar.disabled = true; reenviar.textContent = 'Reenviar correo (' + resto + ' s)'; }
      else { reenviar.disabled = false; reenviar.textContent = 'Reenviar correo'; }
    };
    pintar();
    var t = setInterval(function () { resto -= 1; pintar(); if (resto <= 0) clearInterval(t); }, 1000);
  }
})();
