"""Modelos de SECACACAO. Cada fila pertenece a un usuario; las vistas siempre filtran por request.user."""

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

U = settings.AUTH_USER_MODEL


class Perfil(models.Model):
    PRODUCTOR, ADMIN = 'productor', 'admin'
    ROLES = [(PRODUCTOR, 'Usuario'), (ADMIN, 'Administrador')]
    user = models.OneToOneField(U, on_delete=models.CASCADE, related_name='perfil')
    rol = models.CharField(max_length=10, choices=ROLES, default=PRODUCTOR)
    finca = models.CharField(max_length=80)
    usuario = models.CharField('usuario', max_length=30)  # nombre visible, único sin distinguir mayúsculas

    class Meta:
        constraints = [models.UniqueConstraint(Lower('usuario'), name='perfiles_usuario_uq')]

    @property
    def es_admin(self):
        return self.rol == self.ADMIN

    def __str__(self):
        return self.usuario


class Ajustes(models.Model):
    user = models.OneToOneField(U, on_delete=models.CASCADE, related_name='ajustes')
    limite_hr = models.PositiveSmallIntegerField(default=75)   # RF: 60–90 %
    limite_t = models.PositiveSmallIntegerField(default=45)    # 35–55 °C
    alerta_nodo = models.BooleanField(default=True)
    aviso_telefono = models.BooleanField(default=True)
    minutos_sin_lectura = models.PositiveSmallIntegerField(default=5)
    simulacion = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = 'ajustes'


class Area(models.Model):
    user = models.ForeignKey(U, on_delete=models.CASCADE, related_name='areas')
    nombre = models.CharField(max_length=40)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['creada_en', 'id']
        constraints = [models.UniqueConstraint(Lower('nombre'), 'user', name='areas_nombre_uq')]

    def __str__(self):
        return self.nombre


class Sensor(models.Model):
    user = models.ForeignKey(U, on_delete=models.CASCADE, related_name='sensores')
    codigo = models.CharField(max_length=20)
    bateria = models.PositiveSmallIntegerField(default=80)
    simulado = models.BooleanField(default=True)
    pausado = models.BooleanField(default=False)  # demostración: simula pérdida de señal
    ble_id = models.CharField(max_length=120, blank=True, default='')

    class Meta:
        ordering = ['codigo']
        constraints = [models.UniqueConstraint(fields=['user', 'codigo'], name='sensores_codigo_uq')]

    def __str__(self):
        return self.codigo


class Lote(models.Model):
    user = models.ForeignKey(U, on_delete=models.CASCADE, related_name='lotes')
    codigo = models.CharField(max_length=12)
    area = models.ForeignKey(Area, on_delete=models.PROTECT, related_name='lotes')
    sensor = models.OneToOneField(Sensor, on_delete=models.PROTECT, related_name='lote')
    fecha_inicio = models.DateField()
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['creado_en', 'id']
        constraints = [models.UniqueConstraint(Lower('codigo'), 'user', name='lotes_codigo_uq')]

    def __str__(self):
        return self.codigo


class Lectura(models.Model):
    lote = models.ForeignKey(Lote, on_delete=models.CASCADE, related_name='lecturas')
    tomada_en = models.DateTimeField(db_index=True)
    temperatura = models.FloatField()
    humedad = models.FloatField()

    class Meta:
        ordering = ['tomada_en']
        constraints = [models.UniqueConstraint(fields=['lote', 'tomada_en'], name='lecturas_lote_tiempo_uq')]
        indexes = [models.Index(fields=['lote', '-tomada_en'])]


class Alerta(models.Model):
    TIPOS = [('humedad', 'Humedad'), ('temperatura', 'Temperatura')]
    user = models.ForeignKey(U, on_delete=models.CASCADE, related_name='alertas')
    lote = models.ForeignKey(Lote, on_delete=models.CASCADE, related_name='alertas')
    tipo = models.CharField(max_length=12, choices=TIPOS)
    valor = models.FloatField()
    limite = models.FloatField()
    creada_en = models.DateTimeField()
    revisada_en = models.DateTimeField(null=True, blank=True)
    revisada_por = models.CharField(max_length=30, blank=True, default='')

    class Meta:
        ordering = ['-creada_en']
