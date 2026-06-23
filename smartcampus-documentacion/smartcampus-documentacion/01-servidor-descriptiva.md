# Smart Campus · Servidor containerizado · Documentación descriptiva

## 1. Propósito

La implementación containerizada corresponde a la parte de servidor del sistema Smart Campus. Su función es recibir telemetría eléctrica enviada por nodos ESP32, persistirla, exponerla mediante una API HTTP y presentarla en un panel web. Esta parte no reemplaza al firmware del microcontrolador; opera como el punto central donde convergen las mediciones y los reportes manuales.

El objetivo de esta versión es que la instancia de servidor sea transferible y automatizable. En lugar de ejecutar manualmente Mosquitto, Flask, scripts Python y archivos HTML dispersos, el despliegue queda empaquetado como servicios Compose compatibles con Docker y Podman. El sistema puede levantarse con un comando, conservar sus datos mediante volúmenes y reiniciarse automáticamente ante fallos de proceso o reinicios del host.

## 2. Alcance de la implementación

El servidor cubre cuatro responsabilidades principales:

1. Recibir mensajes MQTT desde los dispositivos ESP32.
2. Guardar lecturas y reportes en una base SQLite persistente.
3. Publicar una API REST para consultar estado, histórico, predicción y reportes.
4. Servir un dashboard web que consume la API desde el navegador.

No controla actuadores, no administra generadores, no modifica el comportamiento físico de la red eléctrica y no programa los ESP32. Su papel es de observabilidad, registro y visualización.

## 3. Estructura lógica

El despliegue se organiza como una pequeña topología de servicios:

```text
ESP32
  └─ MQTT
      └─ broker
          └─ subscriber
              └─ SQLite
                  └─ api
                      └─ frontend
                          └─ navegador
```

Cada componente tiene una función aislada. El broker no conoce la base de datos. El suscriptor no sirve páginas web. La API no se conecta directamente al ESP32. El frontend no accede a SQLite. Esta separación permite reiniciar o inspeccionar cada pieza sin confundir responsabilidades.

## 4. Servicios Compose

El archivo `compose.yaml` define cuatro servicios.

### broker

Usa la imagen `eclipse-mosquitto:2.0`. Escucha en el puerto MQTT interno `1883` y publica ese puerto al host mediante la variable `MQTT_PORT`, cuyo valor por defecto es `1883`.

Su configuración está en `mosquitto/mosquitto.conf`. La persistencia del broker se conserva en el volumen `broker_data`. El broker acepta conexiones anónimas en la configuración incluida, lo cual simplifica el uso con ESP32 durante el despliegue inicial. En una red real debe colocarse detrás de una red controlada o endurecerse con autenticación, TLS o segmentación de red.

### api

Construye la imagen local `smartcampus-api:local` desde `server/Containerfile`. Ejecuta la aplicación Flask con Gunicorn, no con el servidor de desarrollo. Expone el puerto interno `5000`, publicado al host mediante `API_PORT`, con valor por defecto `5000`.

La API inicializa la base de datos, valida entradas, consulta lecturas y reportes, y calcula riesgo predictivo cuando hay datos suficientes. Comparte el volumen `smartcampus_data`, donde quedan almacenados `smartcampus.db` y el artefacto del modelo predictivo.

### subscriber

Usa la misma imagen que la API, pero ejecuta otro comando: `python -m smartcampus.mqtt_subscriber`. Su responsabilidad es conectarse al broker, suscribirse a los tópicos esperados y guardar lecturas válidas en SQLite.

El servicio tiene reconexión MQTT, validación de payload, rechazo de mensajes mal formados y manejo de parada por señales del sistema. Al compartir el volumen `smartcampus_data` con la API, ambas piezas operan sobre la misma base.

### frontend

Construye la imagen `smartcampus-frontend:local` desde `frontend/Containerfile`. Usa Nginx no privilegiado y escucha internamente en `8080`, publicado mediante `DASHBOARD_PORT`, con valor por defecto `8080`.

El frontend sirve `index.html` y proxy inverso para `/api`. Esto permite que el navegador acceda a la API como ruta relativa, sin hardcodear `localhost:5000` en el JavaScript. El dashboard muestra mapa, tarjetas de estado, histórico de voltaje, riesgo predictivo y reportes.

## 5. Persistencia

La persistencia principal está en el volumen `smartcampus_data`. Ahí viven:

```text
/data/smartcampus.db
/data/modelo_prediccion.joblib
```

La base SQLite contiene tres tablas:

```text
facultades
lecturas
reportes_falla
```

La tabla de facultades se inicializa automáticamente con tres puntos de monitoreo:

```text
Ing. Electronica       smartcampus/facultad1/electronica
Medicina Tropical      smartcampus/facultad2/medicina_tropical
Rectorado              smartcampus/facultad3/rectorado
```

Las lecturas se insertan cuando el suscriptor recibe mensajes válidos en esos tópicos. Los reportes se insertan desde el dashboard o desde llamadas HTTP al endpoint correspondiente.

El volumen `broker_data` conserva datos propios de Mosquitto. Si se elimina con `down -v`, se pierden esos datos junto con la base y el modelo almacenados en volúmenes.

## 6. API HTTP

La API expone los siguientes endpoints:

```text
GET  /health
GET  /api/estado
GET  /api/facultades
GET  /api/historico/<facultad_id>
GET  /api/prediccion/<facultad_id>
POST /api/reportes
GET  /api/reportes
PUT  /api/reportes/<reporte_id>
```

`/health` permite verificar que el proceso HTTP está vivo.

`/api/estado` devuelve el estado más reciente por facultad. Incluye los campos de telemetría y dos campos operativos importantes: `segundos_desde_lectura` y `telemetria_activa`. El segundo se calcula comparando la antigüedad de la última lectura con `SMARTCAMPUS_STALE_AFTER_SECONDS`. Por defecto, si una facultad no reporta durante más de 15 segundos, queda marcada como sin telemetría activa.

`/api/facultades` devuelve el catálogo de facultades con coordenadas y tópicos MQTT.

`/api/historico/<facultad_id>` devuelve lecturas recientes de una facultad. Acepta el parámetro `limite`, limitado por `SMARTCAMPUS_MAX_HISTORY_LIMIT`.

`/api/prediccion/<facultad_id>` calcula un riesgo de corte usando el modelo local. Si no hay lecturas, responde que no hay datos suficientes.

`/api/reportes` permite crear y consultar reportes manuales. Los tipos de falla y estados aceptados están restringidos para evitar valores arbitrarios.

## 7. MQTT y contrato de telemetría

El servidor escucha por defecto estos tópicos:

```text
smartcampus/facultad1/electronica
smartcampus/facultad2/medicina_tropical
smartcampus/facultad3/rectorado
```

Cada mensaje esperado es JSON. Los campos mínimos útiles para el backend son:

```json
{
  "voltaje": 12.0,
  "corriente": 0.8,
  "generador_activo": false,
  "hay_red": true,
  "estado": 2
}
```

El firmware refactorizado envía además `device_id`, `facultad`, `timestamp`, `seq`, `rssi` y `muestras`. El backend acepta esos campos adicionales, pero no depende de ellos para insertar la lectura. La facultad se identifica por el tópico MQTT, no por el texto del payload.

Los estados eléctricos siguen esta codificación:

```text
0 = corte o ausencia de alimentación detectada
1 = red ausente con respaldo/generador activo
2 = red eléctrica disponible
```

## 8. Modelo predictivo

El módulo de predicción entrena o carga un `RandomForestClassifier`. Si existe un modelo compatible en `/data/modelo_prediccion.joblib`, lo carga. Si no existe o no puede cargarse, genera uno nuevo.

Cuando hay suficientes lecturas reales, el dataset usa el estado futuro de cada facultad como objetivo: se estima si la siguiente lectura corresponde a corte. Si todavía no hay suficientes registros reales, se usa un dataset simulado para mantener funcional el dashboard. Esto significa que el riesgo inicial sirve como señal demostrativa, no como indicador calibrado con datos operativos del campus.

El modelo se cachea en memoria durante la vida del proceso API, evitando leerlo desde disco en cada solicitud.

## 9. Seguridad y límites actuales

La implementación evita el servidor de desarrollo de Flask, usa Nginx con cabeceras básicas, restringe tamaño de payload HTTP, valida tipos de reportes y valida mensajes MQTT antes de insertarlos.

Aun así, el despliegue base está pensado para red controlada. El broker MQTT incluido permite conexiones anónimas y sin cifrado. Esto facilita el arranque con ESP32, pero no debe exponerse a Internet. Si el host está en una red compartida, el puerto MQTT debe protegerse mediante firewall, VLAN, túnel, autenticación del broker o una red aislada.

La API tampoco implementa autenticación de usuarios. Para una demo local es suficiente; para operación institucional conviene agregar autenticación, roles, control de acceso y auditoría de cambios en reportes.

## 10. Relación con el firmware ESP32

El servidor espera recibir datos desde nodos ESP32 en el puerto MQTT publicado por el host. Dentro de Compose, el suscriptor usa el nombre interno `broker`; el ESP32 no puede usar ese nombre porque está fuera de la red interna de contenedores.

Por eso, en el firmware el valor `MqttHost` debe ser la IP LAN del equipo que ejecuta Compose. Por ejemplo, si el servidor está en `192.168.1.50`, el ESP32 debe apuntar a esa IP y al puerto `1883`, salvo que se haya cambiado `MQTT_PORT`.

## 11. Operación esperada

Con el servidor levantado y el firmware configurado, el flujo esperado es el siguiente:

1. El ESP32 se conecta a la red WiFi.
2. El ESP32 se conecta al broker MQTT del servidor.
3. El ESP32 publica lecturas en los tópicos configurados.
4. El broker recibe los mensajes.
5. El suscriptor valida el JSON y lo inserta en SQLite.
6. La API consulta SQLite.
7. El dashboard refresca el estado cada pocos segundos.
8. Si un ESP32 deja de enviar lecturas, el dashboard marca la facultad como sin telemetría.

## 12. Fallos habituales y lectura operativa

Si el dashboard abre pero muestra “sin datos”, el frontend está funcionando, pero no hay lecturas guardadas. Debe revisarse el suscriptor, el broker y la configuración MQTT del ESP32.

Si `/health` responde, la API está viva. Si `/api/estado` responde con facultades pero sin voltaje, la base existe y fue inicializada, pero aún no ha recibido telemetría.

Si el suscriptor registra rechazos de mensajes, el ESP32 está publicando en el broker, pero el payload no cumple el contrato esperado.

Si el ESP32 no conecta al broker, normalmente el problema es IP incorrecta, firewall, puerto no publicado, red WiFi distinta o broker no levantado.

