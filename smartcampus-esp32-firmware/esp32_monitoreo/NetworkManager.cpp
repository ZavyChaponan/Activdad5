#include "NetworkManager.h"
#include "SmartCampusConfig.h"
#include <WiFi.h>

namespace SmartCampus {

NetworkManager::NetworkManager(PubSubClient &mqttClient)
  : client(mqttClient),
    lastWifiAttempt(0),
    lastMqttAttempt(0),
    wifiBackoffMs(SmartCampusConfig::WifiReconnectMinMs),
    mqttBackoffMs(SmartCampusConfig::MqttReconnectMinMs),
    statusOnlinePublished(false) {}

void NetworkManager::begin() {
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  client.setServer(SmartCampusConfig::MqttHost, SmartCampusConfig::MqttPort);
  client.setKeepAlive(SmartCampusConfig::MqttKeepAliveSeconds);
  client.setSocketTimeout(SmartCampusConfig::MqttSocketTimeoutSeconds);
  client.setBufferSize(SmartCampusConfig::MqttBufferSize);
  lastWifiAttempt = millis() - SmartCampusConfig::WifiReconnectMinMs;
  lastMqttAttempt = millis() - SmartCampusConfig::MqttReconnectMinMs;
}

void NetworkManager::loop() {
  const uint32_t now = millis();
  maintainWifi(now);
  maintainMqtt(now);
  if (client.connected()) {
    client.loop();
  }
}

bool NetworkManager::online() const {
  return WiFi.status() == WL_CONNECTED && client.connected();
}

bool NetworkManager::mqttOnline() const {
  return client.connected();
}

void NetworkManager::maintainWifi(uint32_t now) {
  if (!configured()) {
    return;
  }
  if (WiFi.status() == WL_CONNECTED) {
    wifiBackoffMs = SmartCampusConfig::WifiReconnectMinMs;
    return;
  }
  if (elapsed(now, lastWifiAttempt, wifiBackoffMs)) {
    connectWifi(now);
  }
}

void NetworkManager::maintainMqtt(uint32_t now) {
  if (WiFi.status() != WL_CONNECTED) {
    statusOnlinePublished = false;
    return;
  }
  if (client.connected()) {
    if (!statusOnlinePublished) {
      publishStatus("online");
      statusOnlinePublished = true;
    }
    mqttBackoffMs = SmartCampusConfig::MqttReconnectMinMs;
    return;
  }
  statusOnlinePublished = false;
  if (elapsed(now, lastMqttAttempt, mqttBackoffMs)) {
    connectMqtt(now);
  }
}

void NetworkManager::connectWifi(uint32_t now) {
  lastWifiAttempt = now;
  WiFi.disconnect(false, false);
  WiFi.begin(SmartCampusConfig::WifiSsid, SmartCampusConfig::WifiPassword);
  wifiBackoffMs = growBackoff(wifiBackoffMs, SmartCampusConfig::WifiReconnectMaxMs);
}

void NetworkManager::connectMqtt(uint32_t now) {
  lastMqttAttempt = now;
  const bool hasCredentials = SmartCampusConfig::MqttUsername[0] != '\0';
  bool connected = false;

  if (hasCredentials) {
    connected = client.connect(
      SmartCampusConfig::DeviceId,
      SmartCampusConfig::MqttUsername,
      SmartCampusConfig::MqttPassword,
      SmartCampusConfig::StatusTopic,
      1,
      SmartCampusConfig::RetainStatus,
      "offline"
    );
  } else {
    connected = client.connect(
      SmartCampusConfig::DeviceId,
      SmartCampusConfig::StatusTopic,
      1,
      SmartCampusConfig::RetainStatus,
      "offline"
    );
  }

  if (connected) {
    mqttBackoffMs = SmartCampusConfig::MqttReconnectMinMs;
    publishStatus("online");
    statusOnlinePublished = true;
    return;
  }

  mqttBackoffMs = growBackoff(mqttBackoffMs, SmartCampusConfig::MqttReconnectMaxMs);
}

void NetworkManager::publishStatus(const char *status) {
  client.publish(SmartCampusConfig::StatusTopic, status, SmartCampusConfig::RetainStatus);
}

bool NetworkManager::elapsed(uint32_t now, uint32_t previous, uint32_t interval) {
  return static_cast<uint32_t>(now - previous) >= interval;
}

uint32_t NetworkManager::growBackoff(uint32_t current, uint32_t maximum) {
  if (current >= maximum / 2) {
    return maximum;
  }
  return current * 2;
}

bool NetworkManager::configured() {
  return SmartCampusConfig::WifiSsid[0] != '\0' && SmartCampusConfig::MqttHost[0] != '\0';
}

}
