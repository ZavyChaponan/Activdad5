#pragma once

#include <Arduino.h>

namespace SmartCampus {

enum class PowerState : uint8_t {
  Outage = 0,
  Backup = 1,
  Grid = 2
};

struct AnalogCalibration {
  float referenceVoltage;
  float maxAdcValue;
  float offsetVoltage;
  float sensitivity;
};

struct MonitorPoint {
  const char *faculty;
  const char *topic;
  uint8_t voltagePin;
  uint8_t currentPin;
  uint8_t generatorPin;
  AnalogCalibration voltageCalibration;
  AnalogCalibration currentCalibration;
};

struct Reading {
  float voltage;
  float current;
  bool generatorActive;
  bool gridAvailable;
  PowerState state;
  uint32_t sampleCount;
};

}
