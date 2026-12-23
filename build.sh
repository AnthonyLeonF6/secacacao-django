#!/usr/bin/env bash
# Se ejecuta en Render al publicar: instala, junta los archivos estáticos y crea/actualiza las tablas en Supabase.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
