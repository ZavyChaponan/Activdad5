# Smart Campus · Servidor containerizado · Guía instructiva

## 1. Qué vas a levantar

Este despliegue inicia cuatro servicios:

```text
broker      Mosquitto MQTT
api         API Flask/Gunicorn
subscriber  receptor MQTT que guarda lecturas
frontend    dashboard web con Nginx
```

El firmware ESP32 no se ejecuta dentro de contenedores. El ESP32 se conecta por WiFi al broker MQTT publicado por el host.

## 2. Requisitos

Necesitas uno de estos entornos:

```text
Docker con Docker Compose
Podman con podman compose o podman-compose
```

También necesitas una terminal en la carpeta del proyecto containerizado.

## 3. Entrar al proyecto

Descomprime el paquete del servidor y entra a la carpeta:

```sh
cd smartcampus-containerized
```

Debe existir este archivo:

```sh
ls compose.yaml
```

## 4. Configuración opcional

Puedes crear un archivo `.env` junto a `compose.yaml`:

```env
DASHBOARD_PORT=8080
API_PORT=5000
MQTT_PORT=1883
SMARTCAMPUS_STALE_AFTER_SECONDS=15
SMARTCAMPUS_LOG_LEVEL=INFO
SMARTCAMPUS_ALLOWED_ORIGINS=
```

Si no lo creas, se usan esos valores por defecto.

## 5. Levantar con Docker

```sh
docker compose up -d --build
```

Verifica servicios:

```sh
docker compose ps
```

Ver logs generales:

```sh
docker compose logs -f
```

Ver solo el receptor MQTT:

```sh
docker compose logs -f subscriber
```

## 6. Levantar con Podman

Primero intenta:

```sh
podman compose up -d --build
```

Si tu instalación usa el comando clásico:

```sh
podman-compose up -d --build
```

Verifica servicios:

```sh
podman compose ps
```

O, si corresponde:

```sh
podman-compose ps
```

## 7. Probar que el servidor responde

API:

```sh
curl http://localhost:5000/health
```

Estado inicial:

```sh
curl http://localhost:5000/api/estado
```

Dashboard:

```text
http://localhost:8080
```

Al inicio puede aparecer sin lecturas. Eso es normal hasta que el ESP32 publique telemetría.

## 8. Obtener la IP que debe usar el ESP32

El ESP32 no debe usar `localhost` ni `broker`. Debe usar la IP LAN del equipo donde corre Compose.

En Linux:

```sh
hostname -I
```

También puedes revisar interfaces:

```sh
ip -4 addr
```

Ejemplo:

```text
Servidor: 192.168.1.50
MQTT:     192.168.1.50:1883
Dashboard http://192.168.1.50:8080
```

Ese valor debe ir en `MqttHost` dentro del firmware ESP32.

## 9. Comprobar recepción de telemetría

Con el ESP32 encendido y configurado, revisa:

```sh
docker compose logs -f subscriber
```

O en Podman:

```sh
podman compose logs -f subscriber
```

Debes ver registros de lecturas almacenadas. Luego abre:

```text
http://localhost:8080
```

Las tarjetas de facultades deben mostrar voltaje, corriente, estado y antigüedad de la lectura.

## 10. Detener el sistema

Docker:

```sh
docker compose down
```

Podman:

```sh
podman compose down
```

Detener y borrar datos persistentes:

```sh
docker compose down -v
```

O:

```sh
podman compose down -v
```

Usa `-v` solo si quieres eliminar base de datos, lecturas, reportes y artefactos persistentes.

## 11. Diagnóstico rápido

Dashboard no abre:

```sh
docker compose ps
```

API no responde:

```sh
docker compose logs api
```

No llegan lecturas:

```sh
docker compose logs subscriber
```

Broker no recibe conexiones:

```sh
docker compose logs broker
```

Si el ESP32 no conecta, revisa cuatro cosas: IP LAN del servidor, puerto MQTT publicado, firewall del host y que ESP32 y servidor estén en la misma red alcanzable.

