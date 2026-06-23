#include "SensorSampler.h"
#include "SmartCampusConfig.h"
#include <math.h>

namespace SmartCampus {

void SensorSampler::begin() {
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);
  for (size_t index = 0; index < SmartCampusConfig::PointCount; ++index) {
    pinMode(SmartCampusConfig::Points[index].generatorPin, SmartCampusConfig::GeneratorInputMode);
  }
}

Reading SensorSampler::read(const MonitorPoint &point) const {
  double voltageSum = 0.0;
  double currentSum = 0.0;
  uint32_t samples = 0;
  const uint32_t deadline = millis() + SmartCampusConfig::SampleWindowMs;

  while ((int32_t)(millis() - deadline) < 0) {
    const float voltageSignal = toVoltage(analogRead(point.voltagePin), point.voltageCalibration) - point.voltageCalibration.offsetVoltage;
    const float currentSignal = toVoltage(analogRead(point.currentPin), point.currentCalibration) - point.currentCalibration.offsetVoltage;
    voltageSum += static_cast<double>(voltageSignal) * static_cast<double>(voltageSignal);
    currentSum += static_cast<double>(currentSignal) * static_cast<double>(currentSignal);
    ++samples;
    delayMicroseconds(SmartCampusConfig::SampleIntervalUs);
  }

  if (samples == 0) {
    const float voltageSignal = toVoltage(analogRead(point.voltagePin), point.voltageCalibration) - point.voltageCalibration.offsetVoltage;
    const float currentSignal = toVoltage(analogRead(point.currentPin), point.currentCalibration) - point.currentCalibration.offsetVoltage;
    voltageSum = static_cast<double>(voltageSignal) * static_cast<double>(voltageSignal);
    currentSum = static_cast<double>(currentSignal) * static_cast<double>(currentSignal);
    samples = 1;
  }

  const float voltageRms = sanitize(sqrt(voltageSum / samples) / point.voltageCalibration.sensitivity);
  const float currentRms = sanitize(fabs(sqrt(currentSum / samples) / point.currentCalibration.sensitivity));
  const bool generatorActive = readGenerator(point.generatorPin);
  const bool gridAvailable = voltageRms >= SmartCampusConfig::GridVoltageThreshold;

  return Reading {
    voltageRms,
    currentRms,
    generatorActive,
    gridAvailable,
    resolveState(gridAvailable, generatorActive),
    samples
  };
}

float SensorSampler::toVoltage(uint16_t raw, const AnalogCalibration &calibration) {
  return (static_cast<float>(raw) * calibration.referenceVoltage) / calibration.maxAdcValue;
}

float SensorSampler::sanitize(float value) {
  if (!isfinite(value) || value < 0.0f) {
    return 0.0f;
  }
  return value;
}

PowerState SensorSampler::resolveState(bool gridAvailable, bool generatorActive) {
  if (gridAvailable) {
    return PowerState::Grid;
  }
  if (generatorActive) {
    return PowerState::Backup;
  }
  return PowerState::Outage;
}

bool SensorSampler::readGenerator(uint8_t pin) {
  const bool high = digitalRead(pin) == HIGH;
  return SmartCampusConfig::GeneratorActiveHigh ? high : !high;
}

}
