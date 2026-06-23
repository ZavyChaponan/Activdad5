#pragma once

#include <Arduino.h>
#include <PubSubClient.h>
#include "SmartCampusTypes.h"

namespace SmartCampus {

class MqttPublisher {
public:
  explicit MqttPublisher(PubSubClient &mqttClient);
  bool publish(const MonitorPoint &point, const Reading &reading, uint32_t sequence, int32_t rssi);

private:
  PubSubClient &client;
  static int stateCode(PowerState state);
  static bool booleanText(bool value);
};

}
