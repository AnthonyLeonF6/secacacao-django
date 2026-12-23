from django.urls import path

from . import views, views_admin, views_auth

urlpatterns = [
    # acceso
    path('ingresar/', views_auth.ingresar, name='ingresar'),
    path('crear-cuenta/', views_auth.crear_cuenta, name='crear_cuenta'),
    path('confirmar/<uidb64>/<token>/', views_auth.confirmar_correo, name='confirmar_correo'),
    path('reenviar-confirmacion/', views_auth.reenviar_confirmacion, name='reenviar_confirmacion'),
    path('restablecer/', views_auth.restablecer_pedir, name='restablecer_pedir'),
    path('restablecer/<uidb64>/<token>/', views_auth.restablecer_nueva, name='restablecer_nueva'),
    path('salir/', views_auth.salir, name='salir'),
    path('api/usuario-disponible/', views_auth.usuario_disponible, name='usuario_disponible'),
    # pantallas
    path('', views.panel, name='panel'),
    path('lote/<str:codigo>/', views.lote, name='lote'),
    path('lote/<str:codigo>/reconectar/', views.reconectar_sensor, name='reconectar_sensor'),
    path('alertas/', views.alertas, name='alertas'),
    path('alertas/<int:pk>/revisar/', views.revisar_alerta, name='revisar_alerta'),
    path('historial/', views.historial, name='historial'),
    path('registrar-lote/', views.registrar_lote, name='registrar_lote'),
    path('configuracion/', views.configuracion, name='configuracion'),
    path('configuracion/finca/', views.guardar_finca, name='guardar_finca'),
    path('configuracion/areas/agregar/', views.agregar_area, name='agregar_area'),
    path('configuracion/areas/<int:pk>/quitar/', views.quitar_area, name='quitar_area'),
    path('configuracion/limites/restablecer/', views.restablecer_limites, name='restablecer_limites'),
    path('configuracion/sensores/<int:pk>/pausa/', views.alternar_pausa, name='alternar_pausa'),
    path('demo/', views.cargar_demo, name='cargar_demo'),
    path('ayuda/', views.ayuda, name='ayuda'),
    # administración (solo rol administrador)
    path('administracion/', views_admin.administracion, name='administracion'),
    path('administracion/usuarios/<int:pk>/estado/', views_admin.cambiar_estado, name='admin_estado'),
    path('administracion/usuarios/<int:pk>/rol/', views_admin.cambiar_rol, name='admin_rol'),
    path('administracion/usuarios/<int:pk>/reenviar/', views_admin.reenviar_a_usuario, name='admin_reenviar'),
    path('administracion/usuarios/<int:pk>/eliminar/', views_admin.eliminar_usuario, name='admin_eliminar'),
    # API para el navegador
    path('api/ajustes/', views.cambiar_ajustes, name='api_ajustes'),
    path('api/simular/', views.api_simular, name='api_simular'),
    path('api/lectura/', views.api_lectura, name='api_lectura'),
    path('api/sensor-ble/', views.api_sensor_ble, name='api_sensor_ble'),
]
