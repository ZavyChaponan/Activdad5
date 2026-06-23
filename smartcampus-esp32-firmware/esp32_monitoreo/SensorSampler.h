#pragma once

#include <Arduino.h>
#include "SmartCampusTypes.h"

namespace SmartCampus {

class SensorSampler {
public:
  void begin();
  Reading read(const MonitorPoint &point) const;

private:
  static float toVoltage(uint16_t raw, const AnalogCalibration &calibration);
  static float sanitize(float value);
  static PowerState resolveState(bool gridAvailable, bool generatorActive);
  static bool readGenerator(uint8_t pin);
};

}
