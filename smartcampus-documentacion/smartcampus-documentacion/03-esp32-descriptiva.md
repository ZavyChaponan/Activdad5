# Smart Campus · Firmware ESP32 · Documentación descriptiva

## 1. Propósito

El firmware ESP32 es la parte de adquisición del sistema Smart Campus. Su función es medir señales eléctricas asociadas a puntos del campus, clasificar el estado de alimentación y publicar lecturas por MQTT hacia el servidor containerizado.

Esta implementación no ejecuta la API, no guarda base de datos y no muestra interfaz web. El microcontrolador solo mide, interpreta el estado local y transmite telemetría. La persistencia, visualización y reportes pertenecen al despliegue servidor.

## 2. Diseño general

El sketch fue separado en archivos pequeños para evitar un `.ino` monolítico. El archivo principal orquesta el ciclo de ejecución; los headers y fuentes auxiliares contienen configuración, tipos, muestreo, red y publicación MQTT.

Estructura:

```text
esp32_monitoreo/
  esp32_monitoreo.ino
  SmartCampusConfig.h
  SmartCampusTypes.h
  SensorSampler.h
  SensorSampler.cpp
  NetworkManager.h
  NetworkManager.cpp
  MqttPublisher.h
  MqttPublisher.cpp
```

La lógica completa puede resumirse así:

```text
setup
  ├─ inicializa Serial
  ├─ configura ADC y pines digitales
  └─ prepara WiFi y MQTT

loop
  ├─ mantiene WiFi sin bloquear
  ├─ mantiene MQTT sin bloquear
  ├─ si MQTT está conectado, toma la siguiente lectura
  └─ publica JSON en el tópico correspondiente
```

## 3. Responsabilidades por archivo

### esp32_monitoreo.ino

Es el punto de entrada del sketch. Crea las instancias globales de `WiFiClient`, `PubSubClient`, `NetworkManager`, `SensorSampler` y `MqttPublisher`.

Su función es deliberadamente pequeña: inicializa módulos en `setup()` y en `loop()` mantiene conectividad y publica puntos de monitoreo de forma escalonada. No contiene credenciales, calibración ni construcción manual de payloads.

### SmartCampusConfig.h

Contiene los parámetros editables del firmware. Ahí se definen identificador del dispositivo, credenciales WiFi, broker MQTT, intervalos, umbrales, calibración analógica y puntos de monitoreo.

Los valores sensibles se dejan vacíos por defecto:

```text
WifiSsid
WifiPassword
MqttHost
MqttUsername
MqttPassword
```

El firmware no intenta conectarse si no hay SSID WiFi o host MQTT configurado.

### SmartCampusTypes.h

Define los tipos compartidos:

```text
PowerState
AnalogCalibration
MonitorPoint
Reading
```

`PowerState` codifica los tres estados eléctricos que entiende el sistema:

```text
Outage = 0
Backup = 1
Grid = 2
```

### SensorSampler

Encapsula la lectura de sensores. Configura resolución ADC, atenuación y pines digitales de generador. Para cada punto de monitoreo toma muestras durante una ventana temporal, calcula RMS aproximado de voltaje y corriente, lee el pin de generador y resuelve el estado eléctrico.

La regla de estado es:

```text
si voltaje >= umbral de red  → Grid
si no hay red y generador activo → Backup
si no hay red ni generador → Outage
```

### NetworkManager

Administra WiFi y MQTT con reconexión no bloqueante. Evita bucles que congelen el `loop()`, usa backoff progresivo y publica estado `online`/`offline` mediante Last Will and Testament de MQTT.

También configura `keepalive`, `socket timeout` y tamaño de buffer MQTT.

### MqttPublisher

Construye el payload JSON y lo publica en el tópico del punto monitoreado. Usa mensajes retained si está habilitado `RetainTelemetry`, de modo que el broker conserve la última lectura conocida por tópico.

## 4. Puntos de monitoreo incluidos

La configuración incluida declara tres puntos:

```text
Ing. Electronica
  tópico: smartcampus/facultad1/electronica
  voltaje: GPIO32
  corriente: GPIO35
  generador: GPIO16

Medicina Tropical
  tópico: smartcampus/facultad2/medicina_tropical
  voltaje: GPIO33
  corriente: GPIO36
  generador: GPIO17

Rectorado
  tópico: smartcampus/facultad3/rectorado
  voltaje: GPIO34
  corriente: GPIO39
  generador: GPIO18
```

Los GPIO 32, 33, 34, 35, 36 y 39 pertenecen a ADC1, lo cual es conveniente en ESP32 porque ADC2 puede entrar en conflicto con WiFi. Los GPIO 34 a 39 son solo entrada; en esta configuración se usan únicamente como entradas analógicas.

## 5. Contrato MQTT

Cada punto publica en su tópico específico. El servidor identifica la facultad por tópico, no por el nombre enviado en el JSON.

Payload publicado:

```json
{
  "device_id": "esp32_smartcampus_01",
  "facultad": "Ing. Electronica",
  "voltaje": 12.34,
  "corriente": 0.82,
  "generador_activo": false,
  "hay_red": true,
  "estado": 2,
  "timestamp": 123456,
  "seq": 27,
  "rssi": -61,
  "muestras": 145
}
```

Campos principales:

```text
voltaje             RMS estimado de voltaje
corriente           RMS estimado de corriente
generador_activo    estado digital del respaldo/generador
hay_red             resultado del umbral de voltaje
estado              0, 1 o 2 según PowerState
timestamp           millis() del ESP32
seq                 contador monotónico de publicación
rssi                intensidad WiFi
muestras            cantidad de muestras usadas en la ventana
```

El tópico de estado del dispositivo es:

```text
smartcampus/esp32_smartcampus_01/status
```

El firmware publica `online` al conectar y configura `offline` como Last Will.

## 6. Conectividad

El firmware usa WiFi en modo estación y desactiva ahorro de energía WiFi para reducir latencias e intermitencias.

La reconexión WiFi y MQTT es no bloqueante. Si se pierde la red, el programa no queda atrapado esperando dentro de un `while`. En su lugar, reintenta con backoff entre `WifiReconnectMinMs` y `WifiReconnectMaxMs`, y entre `MqttReconnectMinMs` y `MqttReconnectMaxMs` para MQTT.

Esto permite que el microcontrolador siga ejecutando su ciclo principal y recupere conectividad cuando el entorno vuelva a estar disponible.

## 7. Muestreo y calibración

La medición usa:

```text
SampleWindowMs = 40
SampleIntervalUs = 250
GridVoltageThreshold = 8.0
```

Durante cada ventana se toman muestras analógicas de voltaje y corriente, se resta el offset configurado y se calcula RMS. Luego se divide por la sensibilidad configurada para cada sensor.

La calibración incluida es base, no universal:

```text
referenceVoltage = 3.3
maxAdcValue      = 4095.0
offsetVoltage    = 1.65
sensitivity      = 0.0034 para voltaje
sensitivity      = 0.066 para corriente
```

Estos valores deben ajustarse al módulo sensor real, divisor, escala, alimentación, offset y montaje. Sin calibración física, los valores son útiles para integración de software, pero no deben tratarse como mediciones instrumentales confiables.

## 8. Seguridad eléctrica

El ESP32 no debe conectarse directamente a red eléctrica ni a señales superiores a 3.3 V en sus GPIO. Los sensores de voltaje y corriente deben entregar una señal segura, aislada o acondicionada, dentro del rango permitido por el microcontrolador.

Toda medición de red eléctrica debe realizarse con módulos adecuados, aislamiento, fusibles, caja de protección y revisión de una persona competente en electricidad. El firmware solo interpreta señales que ya llegan acondicionadas; no mitiga riesgos de cableado, aislamiento o contacto con tensión peligrosa.

## 9. Relación con el servidor containerizado

El ESP32 debe apuntar al broker MQTT publicado por el host donde corre Compose. Dentro del servidor, el suscriptor usa el nombre interno `broker`, pero el ESP32 no puede resolver ese nombre. Debe usarse la IP LAN del equipo servidor.

Ejemplo:

```text
Host del servidor: 192.168.1.50
MqttHost:          192.168.1.50
MqttPort:          1883
```

Los tópicos del firmware deben coincidir con los tópicos registrados por el backend. Si se cambia un tópico en `SmartCampusConfig.h`, también debe actualizarse la semilla de facultades o la configuración equivalente en el servidor.

## 10. Comportamiento esperado

Cuando el firmware está correctamente configurado:

1. El ESP32 arranca.
2. Inicializa ADC y pines de generador.
3. Se conecta a WiFi.
4. Se conecta al broker MQTT.
5. Publica `online` en el tópico de estado.
6. Publica lecturas retained en cada tópico de facultad.
7. Repite el ciclo de medición de forma escalonada.
8. Si pierde conexión, reintenta sin bloquear el programa.

Si el ESP32 se desconecta inesperadamente del broker, el broker puede conservar el último estado `offline` por LWT en el tópico de estado.

