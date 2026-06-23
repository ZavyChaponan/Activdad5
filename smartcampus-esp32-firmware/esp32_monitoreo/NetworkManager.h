#pragma once

#include <Arduino.h>
#include <PubSubClient.h>

namespace SmartCampus {

class NetworkManager {
public:
  explicit NetworkManager(PubSubClient &mqttClient);
  void begin();
  void loop();
  bool online() const;
  bool mqttOnline() const;

private:
  PubSubClient &client;
  uint32_t lastWifiAttempt;
  uint32_t lastMqttAttempt;
  uint32_t wifiBackoffMs;
  uint32_t mqttBackoffMs;
  bool statusOnlinePublished;

  void maintainWifi(uint32_t now);
  void maintainMqtt(uint32_t now);
  void connectWifi(uint32_t now);
  void connectMqtt(uint32_t now);
  void publishStatus(const char *status);
  static bool elapsed(uint32_t now, uint32_t previous, uint32_t interval);
  static uint32_t growBackoff(uint32_t current, uint32_t maximum);
  static bool configured();
};

}
