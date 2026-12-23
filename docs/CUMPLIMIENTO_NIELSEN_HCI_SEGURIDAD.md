# SECACACAO — Cumplimiento de heurísticas de Nielsen, principios de IHC y seguridad

> Nota honesta: esta tabla dice **qué se implementó y dónde verlo**. Que una interfaz «cumpla» Nielsen se confirma con una **evaluación heurística por personas** y una **prueba de usabilidad con productores reales** (ver sección 4). Aquí no se afirma que esté libre de problemas.

## 1. Las 10 heurísticas de Nielsen
| # | Heurística | Qué hace SECACACAO | Dónde |
|---|---|---|---|
| 1 | Visibilidad del estado del sistema | Estado de cada lote con color + ícono + texto (SIN ALERTA / RIESGO / SIN CONEXIÓN); «Última lectura»; estado Bluetooth en la cabecera; botón pasa a «Enviando…» al enviar un formulario; aviso «Sin internet»; mensajes de confirmación tras cada acción. | Panel, cabecera, `auth.js`, `app.js` |
| 2 | Relación entre el sistema y el mundo real | Lenguaje del productor («lote», «secado», «lluvia moje el grano»); formatos de Ecuador (hora, °C, %); aclara que mide el aire y no el grano. | Todas las pantallas, Ayuda |
| 3 | Control y libertad del usuario | Botón «Cancelar» en confirmaciones; «Restablecer límites»; recuperar contraseña; reenviar correo; desactivar en lugar de eliminar cuentas. | Alertas, Configuración, Administración |
| 4 | Consistencia y estándares | Mismos botones, colores, íconos y posiciones en todas las pantallas; estados siempre con el mismo color; menú fijo. | `styles.css`, plantillas base |
| 5 | Prevención de errores | Confirmación antes de revisar una alerta y antes de eliminar una cuenta (muestra cuántos datos se pierden); no se puede quitar el último administrador ni tocar la propia cuenta; límites con control deslizante (rango válido); código de lote validado; no se puede usar un sensor ya asignado; 5 intentos de ingreso y bloqueo temporal. | Registrar lote, Administración, `seguridad.py` |
| 6 | Reconocer antes que recordar | Requisitos de la contraseña visibles y marcados en vivo; botón «Mostrar» contraseña; usuario disponible mientras escribes; menú siempre visible; opciones con texto, no solo íconos. | Crear cuenta |
| 7 | Flexibilidad y eficiencia | Navegación lateral (escritorio) e inferior (celular); filtros y búsqueda en Historial y Administración; datos de demostración; autoguardado de ajustes. | Historial, Administración |
| 8 | Diseño estético y minimalista | Una acción principal por pantalla; sin información decorativa; tarjetas con jerarquía clara. | Todas |
| 9 | Ayudar a reconocer, diagnosticar y corregir errores | Mensajes en español, junto al campo y con la solución («Escribe un correo válido, por ejemplo nombre@correo.com»); páginas 403/404/500 y «formulario vencido» con salida clara. | Formularios, `templates/40x.html` |
| 10 | Ayuda y documentación | Pantalla Ayuda: significado de estados, cómo reconectar, qué mide, correo que no llega, roles, internet. | Ayuda |

## 2. Principios adicionales de IHC / accesibilidad (WCAG 2.2)
- **Perceptible:** estados con color **y** texto **y** ícono (no solo color); `lang="es-EC"`; etiquetas visibles en todos los campos; `aria-live`/`role="alert"` en errores; tablas con `caption` y `scope`.
- **Operable:** todo se usa con teclado; foco visible (`:focus-visible`); enlace «Saltar al contenido»; áreas táctiles de al menos 44 px; respeta «reducir movimiento» del sistema.
- **Comprensible:** idioma sencillo, un mensaje = una idea, formularios con `autocomplete` correcto.
- **Robusto:** HTML semántico (`main`, `nav`, `header`, `h1` por pantalla), `aria-current` en el menú, mensaje si JavaScript está desactivado.
- **8 reglas de oro de Shneiderman:** cubiertas por las filas 1, 3, 4, 5, 6 y 7 (consistencia, atajos, retroalimentación, cierre de diálogos, prevención de errores, deshacer, control, carga de memoria baja).
- **Pendiente / límites conocidos:** no hay modo oscuro; no hay traducción a otros idiomas (kichwa/inglés); contraste revisado visualmente, no con herramienta automática; el Bluetooth solo funciona en navegadores con Web Bluetooth (no Safari/iPhone).

## 3. Seguridad (guía OWASP Top 10, resumida)
| Riesgo | Medida |
|---|---|
| Control de acceso roto | Cada consulta filtra por `request.user`; panel de administración protegido por rol en el servidor (403); el rol **no** se puede elegir al registrarse; pruebas automáticas. |
| Fallas criptográficas | Contraseñas con hash PBKDF2 de Django; HTTPS + HSTS + cookies `Secure` en producción; secretos solo en `.env`. |
| Inyección | ORM de Django (consultas parametrizadas); plantillas con autoescape; sin `mark_safe` con datos del usuario. |
| Diseño inseguro | Cuenta inactiva hasta confirmar correo; enlaces firmados de un solo uso con vencimiento; reenvío limitado a 1/minuto. |
| Configuración incorrecta | `DEBUG=False` en producción; CSP restrictiva (`script-src 'self'`); `X-Frame-Options: DENY`; `nosniff`; `Referrer-Policy`; `Permissions-Policy`; ruta de `/admin/` cambiable; Supabase con RLS activado (su API pública no expone tablas). |
| Componentes vulnerables | Dependencias con rango de versión en `requirements.txt`; revisar con `pip list --outdated`. |
| Fallas de autenticación | Bloqueo tras 5 intentos fallidos (15 min); contraseña ≥ 8, no común, no numérica, no parecida a tus datos; respuestas que no revelan si un correo existe al recuperar clave; sesión de 30 días; redirección `next` validada. |
| Integridad / registro | CSRF activo en todos los formularios y API; el administrador no puede eliminarse ni dejar la plataforma sin administradores. |
| SSRF / otros | La app no pide URLs al servidor. |
**Limitaciones:** el bloqueo de intentos usa la memoria del servidor (se reinicia al reiniciar; en varias instancias haría falta Redis); no hay doble factor (2FA); no hay registro de auditoría persistente de acciones del administrador; no se hizo prueba de penetración profesional.

## 4. Cómo comprobarlo en el curso (propuesta)
1. **Evaluación heurística:** 3 compañeros recorren las pantallas con la tabla 1 y anotan problemas con severidad 0–4.
2. **Prueba de usabilidad:** 5 usuarios (productores o familiares) hacen 5 tareas: crear cuenta, ver un lote en riesgo, revisar una alerta, cambiar un límite, pedir ayuda. Medir: tasa de éxito, tiempo, errores, satisfacción (SUS).
3. **Accesibilidad:** revisar con Lighthouse (pestaña de Chrome) y navegar solo con teclado.
