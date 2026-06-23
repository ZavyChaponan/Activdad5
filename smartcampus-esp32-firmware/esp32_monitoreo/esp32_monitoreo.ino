#include <WiFi.h>
#include <PubSubClient.h>
#include "SmartCampusConfig.h"
#include "NetworkManager.h"
#include "SensorSampler.h"
#include "MqttPublisher.h"

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);
SmartCampus::NetworkManager network(mqttClient);
SmartCampus::SensorSampler sampler;
SmartCampus::MqttPublisher publisher(mqttClient);

uint32_t lastPointPublish = 0;
uint32_t sequence = 0;
size_t currentPoint = 0;

static uint32_t pointIntervalMs() {
  const uint32_t interval = SmartCampusConfig::PublishIntervalMs / SmartCampusConfig::PointCount;
  return interval < 250 ? 250 : interval;
}

static bool elapsed(uint32_t now, uint32_t previous, uint32_t interval) {
  return static_cast<uint32_t>(now - previous) >= interval;
}

static void publishNextPoint() {
  const SmartCampus::MonitorPoint &point = SmartCampusConfig::Points[currentPoint];
  const SmartCampus::Reading reading = sampler.read(point);
  publisher.publish(point, reading, ++sequence, WiFi.RSSI());
  currentPoint = (currentPoint + 1) % SmartCampusConfig::PointCount;
}

void setup() {
  Serial.begin(SmartCampusConfig::SerialBaud);
  sampler.begin();
  network.begin();
  lastPointPublish = millis() - pointIntervalMs();
}

void loop() {
  network.loop();
  const uint32_t now = millis();
  if (network.mqttOnline() && elapsed(now, lastPointPublish, pointIntervalMs())) {
    lastPointPublish = now;
    publishNextPoint();
  }
}
