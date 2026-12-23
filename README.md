# SECACACAO — Django + Supabase (VS Code)

App web para vigilar el secado del cacao (sensor DHT22 + ESP32 por Bluetooth). Proyecto de Interacción Humano-Computador (IHC).

- **Dos roles:** *Usuario* (vigila sus lotes) y *Administrador* (además gestiona las cuentas).
- **Django:** pantallas, usuarios, reglas de alertas. **Supabase:** base de datos Postgres.
- **Correo:** confirmación de cuenta y recuperación de contraseña.
- Cumplimiento de Nielsen / IHC / seguridad: ver `docs/CUMPLIMIENTO_NIELSEN_HCI_SEGURIDAD.md`.

---
## A. Ejecutarlo en tu computadora con Visual Studio Code (Windows)

1. Instala **Python 3.12 o 3.13** (python.org, marca *Add Python to PATH*) y **Visual Studio Code**.
2. En VS Code: *Archivo → Abrir carpeta* → elige `secacacao_django` (la que contiene `manage.py`). Acepta instalar la extensión de Python.
3. Abre la terminal: *Terminal → Nueva terminal*, y ejecuta uno por uno:
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```
   Debe aparecer `(.venv)` al inicio de la línea. **Cada vez que abras una terminal nueva, repite `.venv\Scripts\activate`.**
4. Crea el archivo `.env`: `copy .env.example .env` y ábrelo en VS Code. Completa `DB_HOST`, `DB_USER`, `DB_PASSWORD` (Supabase, ver sección B) y, si quieres correo real, `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` (ver sección C).
   Sin `DB_HOST` usa SQLite local para probar sin Supabase.
5. Crea las tablas y el primer administrador:
```
python manage.py migrate
python manage.py crear_admin --correo tucorreo@gmail.com --usuario admin
```
   (te pide la contraseña por teclado: mínimo 8 caracteres, no solo números).
6. Ejecuta:
```
python manage.py runserver
```
   Abre http://localhost:8000. También puedes pulsar **F5** en VS Code (configuración «SECACACAO: servidor Django»).
7. Prueba: ingresa con el administrador → menú **Administración**. Cierra sesión, **Crear cuenta** como usuario normal → confirma el correo → **Configuración → Cargar datos de demostración**.

Pruebas automáticas: `python manage.py test cacao`
Probar el correo: `python manage.py probar_correo tucorreo@gmail.com`

## B. Supabase (base de datos)
1. supabase.com → **New project** (guarda la contraseña de la base de datos).
2. Botón **Connect** → **Session pooler**. Copia: *Host* (`aws-…pooler.supabase.com`), *Port* 5432, *Database* `postgres`, *User* (`postgres.CODIGOPROYECTO`).
3. Ponlos en `.env` como `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`. **Nunca subas `.env` a GitHub** (ya está en `.gitignore`).
4. Si ves `could not translate host name`: usaste el host directo (solo IPv6); usa el del *Session pooler*. Si ves `password authentication failed`: el usuario debe llevar el código del proyecto (`postgres.xxxx`) y la contraseña debe ser la de la base de datos.

## C. Correo
| Dónde | Qué usar |
|---|---|
| Tu computadora | Gmail: activa *Verificación en 2 pasos* y crea una *contraseña de aplicación* (16 letras) en myaccount.google.com/apppasswords. `.env`: `EMAIL_HOST_USER=tucorreo@gmail.com`, `EMAIL_HOST_PASSWORD=las16letras`. Las cuentas de colegio/universidad suelen tenerlo bloqueado: usa un `@gmail.com` personal. |
| Solo probar | Deja `EMAIL_HOST_USER=` vacío: el enlace aparece en la terminal. |
| Internet (Render gratis) | Render bloquea SMTP en el plan gratis. Usa **Brevo** (HTTPS): ver sección D. |

## D. Publicarlo en internet (Render + Supabase)
1. **GitHub:** crea una cuenta y un repositorio *privado* `secacacao`. Sube el proyecto (con GitHub Desktop: *Add local repository* → *Publish*). Verifica que `.env` NO aparece en GitHub.
2. **Brevo (correo):** crea cuenta en brevo.com → *Senders, domains & dedicated IPs → Senders → Add a sender* con tu Gmail y confirma el correo que te llega → *SMTP & API → API Keys → Generate*. Guarda la clave.
3. **Render:** render.com → *New → Blueprint* → elige tu repositorio (usa `render.yaml`). Te pide valores:
   - `DB_HOST`, `DB_USER`, `DB_PASSWORD`: los de Supabase (sección B).
   - `BREVO_API_KEY`: la clave de Brevo.
   - `DEFAULT_FROM_EMAIL`: `SECACACAO <tu-gmail-verificado-en-brevo@gmail.com>`.
   - `GTM_ID`: opcional (sección E).
4. Espera el *Deploy* (3–5 min). Render te da una dirección `https://secacacao-xxxx.onrender.com`. Ya funciona con HTTPS (necesario para Bluetooth).
5. **Administrador en internet:** el plan gratis no tiene terminal. Como usa la misma base de Supabase, créalo desde tu computadora: `python manage.py crear_admin --correo tucorreo@gmail.com --usuario admin` con tu `.env` apuntando a Supabase.
6. Aviso: en el plan gratis el sitio «duerme» tras 15 min sin visitas; la primera carga tarda ~1 minuto.
7. Bluetooth: funciona en Chrome/Edge de computador y Android, sobre HTTPS. **No funciona en iPhone/Safari** (limitación del navegador, no de la app).

## E. Google Tag Manager / etiqueta de Google (opcional)
1. tagmanager.google.com → crear cuenta y contenedor *Web* → copia el ID `GTM-XXXXXXX` (o `G-XXXXXXXXXX` de Google Analytics).
2. Ponlo en `.env` (`GTM_ID=GTM-XXXXXXX`) o en las variables de Render. Reinicia. La app agrega solo ese script (la política de seguridad CSP lo permite únicamente si `GTM_ID` existe). No se envían datos personales.
3. Publica tu etiqueta en Tag Manager (*Enviar*). Comprueba con *Vista previa* (Preview) en Tag Manager.

## F. Seguridad rápida
- Secretos solo en `.env` / variables de Render, nunca en el código ni en el chat.
- Con `DJANGO_DEBUG=False` (Render lo hace) se activan HTTPS, HSTS y cookies seguras.
- El sitio de administración de Django está en `/gestion-django/` (cámbialo con `ADMIN_URL`).
