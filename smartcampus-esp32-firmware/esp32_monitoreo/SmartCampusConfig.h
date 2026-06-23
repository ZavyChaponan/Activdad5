#pragma once

#include <Arduino.h>
#include "SmartCampusTypes.h"

namespace SmartCampusConfig {

inline constexpr const char DeviceId[] = "esp32_smartcampus_01";
inline constexpr const char WifiSsid[] = "";
inline constexpr const char WifiPassword[] = "";
inline constexpr const char MqttHost[] = "";
inline constexpr uint16_t MqttPort = 1883;
inline constexpr const char MqttUsername[] = "";
inline constexpr const char MqttPassword[] = "";
inline constexpr const char StatusTopic[] = "smartcampus/esp32_smartcampus_01/status";

inline constexpr uint32_t SerialBaud = 115200;
inline constexpr uint32_t PublishIntervalMs = 3000;
inline constexpr uint32_t WifiReconnectMinMs = 2000;
inline constexpr uint32_t WifiReconnectMaxMs = 30000;
inline constexpr uint32_t MqttReconnectMinMs = 2000;
inline constexpr uint32_t MqttReconnectMaxMs = 30000;
inline constexpr uint16_t MqttKeepAliveSeconds = 30;
inline constexpr uint16_t MqttSocketTimeoutSeconds = 2;
inline constexpr uint16_t MqttBufferSize = 768;
inline constexpr bool RetainTelemetry = true;
inline constexpr bool RetainStatus = true;

inline constexpr uint32_t SampleWindowMs = 40;
inline constexpr uint32_t SampleIntervalUs = 250;
inline constexpr float GridVoltageThreshold = 8.0f;
inline constexpr uint8_t GeneratorInputMode = INPUT_PULLDOWN;
inline constexpr bool GeneratorActiveHigh = true;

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

inline constexpr SmartCampus::MonitorPoint Points[] {
  {
    "Ing. Electronica",
    "smartcampus/facultad1/electronica",
    32,
    35,
    16,
    VoltageCalibration,
    CurrentCalibration
  },
  {
    "Medicina Tropical",
    "smartcampus/facultad2/medicina_tropical",
    33,
    36,
    17,
    VoltageCalibration,
    CurrentCalibration
  },
  {
    "Rectorado",
    "smartcampus/facultad3/rectorado",
    34,
    39,
    18,
    VoltageCalibration,
    CurrentCalibration
  }
};

inline constexpr size_t PointCount = sizeof(Points) / sizeof(Points[0]);

}
