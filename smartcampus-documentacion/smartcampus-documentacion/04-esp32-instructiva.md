# Smart Campus · Firmware ESP32 · Guía instructiva

## 1. Qué vas a cargar

Vas a compilar y cargar este sketch en un ESP32:

```text
esp32_monitoreo/esp32_monitoreo.ino
```

El sketch mide tres puntos de monitoreo, calcula estado eléctrico y publica lecturas MQTT hacia el servidor containerizado.

## 2. Requisitos

Necesitas:

```text
ESP32
Arduino IDE o Arduino CLI
Core ESP32 instalado
Librería PubSubClient
Sensores acondicionados para voltaje y corriente
Acceso WiFi a la misma red del servidor
```

El ESP32 debe recibir señales dentro del rango seguro de sus pines. No conectes red eléctrica directamente al microcontrolador.

## 3. Abrir el proyecto

Abre la carpeta:

```text
esp32_monitoreo
```

El archivo principal es:

```text
esp32_monitoreo.ino
```

Todos los `.h` y `.cpp` deben quedar en la misma carpeta del sketch.

## 4. Configurar WiFi y MQTT

Edita `SmartCampusConfig.h`.

Completa estos valores:

```cpp
inline constexpr const char WifiSsid[] = "NOMBRE_DE_TU_WIFI";
inline constexpr const char WifiPassword[] = "CLAVE_DE_TU_WIFI";
inline constexpr const char MqttHost[] = "192.168.1.50";
inline constexpr uint16_t MqttPort = 1883;
```

`MqttHost` debe ser la IP LAN del equipo donde corre el servidor Compose. No uses `localhost` ni `broker` en el ESP32.

Si el broker usa credenciales, completa:

```cpp
inline constexpr const char MqttUsername[] = "usuario";
inline constexpr const char MqttPassword[] = "clave";
```

Si el broker no usa credenciales, déjalos vacíos.

## 5. Revisar pines

La configuración incluida usa:

```text
Ing. Electronica
  GPIO32 voltaje
  GPIO35 corriente
  GPIO16 generador

Medicina Tropical
  GPIO33 voltaje
  GPIO36 corriente
  GPIO17 generador

Rectorado
  GPIO34 voltaje
  GPIO39 corriente
  GPIO18 generador
```

Si tu cableado usa otros pines, cambia los valores dentro de `Points[]` en `SmartCampusConfig.h`.

## 6. Ajustar generador o respaldo

Por defecto:

```cpp
inline constexpr uint8_t GeneratorInputMode = INPUT_PULLDOWN;
inline constexpr bool GeneratorActiveHigh = true;
```

Usa `GeneratorActiveHigh = true` si el pin digital queda en HIGH cuando el generador está activo.

Usa `GeneratorActiveHigh = false` si el módulo entrega LOW cuando el generador está activo.

## 7. Calibrar sensores

Revisa estos bloques:

```cpp
inline constexpr SmartCampus::AnalogCalibration VoltageCalibration {
  3.3f,
  4095.0f,
  1.65f,
  0.0034f
};

inline constexpr SmartCampus::AnalogCalibration CurrentCalibration {
  3.3f,
  4095.0f,
  1.65f,
  0.066f
};
```

Ajusta `offsetVoltage` y `sensitivity` según tus sensores reales. Si no calibras, el flujo MQTT puede funcionar, pero las mediciones pueden no representar valores físicos correctos.

## 8. Compilar y cargar

En Arduino IDE:

```text
1. Selecciona la placa ESP32 correspondiente.
2. Selecciona el puerto serial.
3. Instala PubSubClient si no está instalada.
4. Abre esp32_monitoreo.ino.
5. Compila.
6. Carga al ESP32.
```

Con Arduino CLI, el comando depende del FQBN de tu placa. El patrón es:

```sh
arduino-cli compile --fqbn <fqbn-esp32> esp32_monitoreo
arduino-cli upload -p <puerto> --fqbn <fqbn-esp32> esp32_monitoreo
```

## 9. Verificar conexión

Con el servidor levantado, observa logs del suscriptor:

```sh
docker compose logs -f subscriber
```

O con Podman:

```sh
podman compose logs -f subscriber
```

Si todo está correcto, aparecerán lecturas almacenadas.

También abre el dashboard:

```text
http://IP_DEL_SERVIDOR:8080
```

Las tarjetas deben cambiar de “sin datos” a valores de voltaje, corriente y estado.

## 10. Diagnóstico rápido

No conecta WiFi:

```text
Revisa SSID, clave, cobertura y que el ESP32 use una red compatible.
```

No conecta MQTT:

```text
Revisa MqttHost, MqttPort, firewall y que el broker esté levantado.
```

El dashboard sigue sin datos:

```text
Revisa que los tópicos del firmware coincidan con los tópicos del servidor.
```

Valores eléctricos incoherentes:

```text
Revisa cableado, rango de señal, offset, sensibilidad y alimentación del sensor.
```

Estado de generador invertido:

```text
Cambia GeneratorActiveHigh.
```

Telemetría intermitente:

```text
Revisa calidad WiFi, RSSI, alimentación del ESP32 y logs del broker.
```

