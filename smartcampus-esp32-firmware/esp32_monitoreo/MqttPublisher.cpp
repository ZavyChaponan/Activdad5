#include "MqttPublisher.h"
#include "SmartCampusConfig.h"
#include <stdio.h>

namespace SmartCampus {

MqttPublisher::MqttPublisher(PubSubClient &mqttClient)
  : client(mqttClient) {}

bool MqttPublisher::publish(const MonitorPoint &point, const Reading &reading, uint32_t sequence, int32_t rssi) {
  char payload[512];
  const int length = snprintf(
    payload,
    sizeof(payload),
    "{\"device_id\":\"%s\",\"facultad\":\"%s\",\"voltaje\":%.2f,\"corriente\":%.2f,\"generador_activo\":%s,\"hay_red\":%s,\"estado\":%d,\"timestamp\":%lu,\"seq\":%lu,\"rssi\":%ld,\"muestras\":%lu}",
    SmartCampusConfig::DeviceId,
    point.faculty,
    reading.voltage,
    reading.current,
    booleanText(reading.generatorActive) ? "true" : "false",
    booleanText(reading.gridAvailable) ? "true" : "false",
    stateCode(reading.state),
    static_cast<unsigned long>(millis()),
    static_cast<unsigned long>(sequence),
    static_cast<long>(rssi),
    static_cast<unsigned long>(reading.sampleCount)
  );

  if (length <= 0 || static_cast<size_t>(length) >= sizeof(payload)) {
    return false;
  }

  return client.publish(
    point.topic,
    reinterpret_cast<const uint8_t *>(payload),
    static_cast<unsigned int>(length),
    SmartCampusConfig::RetainTelemetry
  );
}

int MqttPublisher::stateCode(PowerState state) {
  return static_cast<int>(state);
}

bool MqttPublisher::booleanText(bool value) {
  return value;
}

}
