// Conexión Bluetooth de baja energía (Web Bluetooth) con el nodo ESP32 + DHT22.
// El nodo debe exponer el servicio estándar «Environmental Sensing» (0x181A):
//   · Temperatura 0x2A6E → int16 little-endian, centésimas de °C
//   · Humedad     0x2A6F → uint16 little-endian, centésimas de % HR
//   · (opcional) servicio «Battery» 0x180F, característica 0x2A19 → 0–100
// Requiere HTTPS (o localhost) y Chrome/Edge (Android o computador).
window.SecaBluetooth = (function () {
  var disponible = function () { return typeof navigator !== 'undefined' && !!navigator.bluetooth; };
  var conexiones = {};

  function elegir() {
    if (!disponible()) return Promise.reject(new Error('Este navegador no permite Bluetooth. Usa Chrome o Edge (HTTPS o localhost).'));
    return navigator.bluetooth.requestDevice({ acceptAllDevices: true, optionalServices: ['environmental_sensing', 'battery_service'] });
  }

  // Llama a onLectura({temperatura, humedad, bateria}) cada vez que el nodo notifica.
  async function conectar(sensorId, device, cb) {
    if (conexiones[sensorId]) { try { conexiones[sensorId].detener(); } catch (e) { /* ya cerrada */ } }
    var server = await device.gatt.connect();
    var servicio = await server.getPrimaryService('environmental_sensing');
    var tChar = await servicio.getCharacteristic('temperature');
    var hChar = await servicio.getCharacteristic('humidity');
    var actual = { temperatura: null, humedad: null, bateria: null };
    var emitir = function () { if (actual.temperatura != null && actual.humedad != null) cb.onLectura(Object.assign({}, actual)); };
    var alT = function (ev) { actual.temperatura = ev.target.value.getInt16(0, true) / 100; emitir(); };
    var alH = function (ev) { actual.humedad = ev.target.value.getUint16(0, true) / 100; emitir(); };
    tChar.addEventListener('characteristicvaluechanged', alT);
    hChar.addEventListener('characteristicvaluechanged', alH);
    await tChar.startNotifications();
    await hChar.startNotifications();
    try {
      var bat = await server.getPrimaryService('battery_service');
      var nivel = await (await bat.getCharacteristic('battery_level')).readValue();
      actual.bateria = nivel.getUint8(0);
    } catch (e) { /* el nodo no expone batería */ }
    var alCortar = function () { if (cb.onEstado) cb.onEstado('desconectado'); };
    device.addEventListener('gattserverdisconnected', alCortar);
    if (cb.onEstado) cb.onEstado('conectado');
    conexiones[sensorId] = {
      device: device,
      detener: function () {
        device.removeEventListener('gattserverdisconnected', alCortar);
        tChar.removeEventListener('characteristicvaluechanged', alT);
        hChar.removeEventListener('characteristicvaluechanged', alH);
        if (device.gatt.connected) device.gatt.disconnect();
      },
    };
  }

  return { disponible: disponible, elegir: elegir, conectar: conectar };
})();
