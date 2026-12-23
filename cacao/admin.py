from django.contrib import admin

from . import models

for m in (models.Perfil, models.Ajustes, models.Area, models.Sensor, models.Lote, models.Alerta):
    admin.site.register(m)
