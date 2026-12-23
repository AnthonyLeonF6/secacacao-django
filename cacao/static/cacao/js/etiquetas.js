// Google Tag Manager / etiqueta de Google (opcional). Solo se carga si GTM_ID está en el archivo .env.
// No envía datos personales: solo vistas de página. Va en archivo aparte para que la política CSP no necesite scripts en línea.
(function () {
  var tag = document.currentScript;
  var id = tag && tag.getAttribute('data-id');
  if (!id || !/^(GTM|G|AW|UA)-[A-Z0-9-]+$/i.test(id)) return;
  window.dataLayer = window.dataLayer || [];
  var s = document.createElement('script');
  s.async = true;
  if (/^GTM-/i.test(id)) {
    window.dataLayer.push({ 'gtm.start': new Date().getTime(), event: 'gtm.js' });
    s.src = 'https://www.googletagmanager.com/gtm.js?id=' + encodeURIComponent(id);
  } else {
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag('js', new Date());
    window.gtag('config', id, { anonymize_ip: true });
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(id);
  }
  document.head.appendChild(s);
})();
