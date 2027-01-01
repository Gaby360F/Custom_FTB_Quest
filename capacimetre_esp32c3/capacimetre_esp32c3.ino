#include <Arduino.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <esp_timer.h>
#include <math.h>
#include <stdio.h>

constexpr uint8_t I2C_SDA_PIN = 1;
constexpr uint8_t I2C_SCL_PIN = 3;
constexpr uint8_t MEASURE_PIN = 4;
constexpr uint8_t EMITTER_PIN = 0;
constexpr uint8_t BASE_PIN = 5;
constexpr uint8_t DISCHARGE_PIN = 6;
constexpr float SUPPLY_VOLTS = 3.3f;
constexpr float REFERENCE_BIG_OHMS = 10000000.0f;
constexpr float REFERENCE_SMALL_OHMS = 100000.0f;
constexpr float DISCHARGE_RESISTOR_OHMS = 220.0f;
constexpr uint32_t MIN_CHARGE_TIME_MICROS = 100;
constexpr uint32_t MAX_CHARGE_TIME_MICROS = 15000000;
constexpr float MIN_VOLTAGE_RATIO = 0.15f;
constexpr float MAX_VOLTAGE_RATIO = 0.85f;
constexpr uint8_t MEASUREMENT_COUNT = 3;
constexpr float MAX_ESTIMATED_FARADS = 0.001f;

struct Sample {
  uint16_t baselineMillivolts;
  uint16_t millivolts;
  uint16_t emitterMillivolts;
  uint32_t elapsedMicros;
};

enum MeasurementStatus {
  MEASUREMENT_OK,
  CAPACITANCE_TOO_SMALL,
  CAPACITANCE_TOO_LARGE,
  MEASUREMENT_ERROR
};

struct Measurement {
  MeasurementStatus status;
  float farads;
};

Adafruit_SSD1306 display(128, 64, &Wire, -1);

void waitMicros(uint32_t durationMicros) {
  int64_t start = esp_timer_get_time();
  int64_t target = static_cast<int64_t>(durationMicros);
  while (esp_timer_get_time() - start < target) {
    int64_t remaining = target - (esp_timer_get_time() - start);
    if (remaining > 5000) {
      delay(1);
    }
  }
}

uint32_t dischargeTimeMillis(float capacitanceFarads) {
  float milliseconds = 4000.0f * DISCHARGE_RESISTOR_OHMS * capacitanceFarads;
  if (milliseconds < 3.0f) {
    return 3;
  }
  if (milliseconds > 1500.0f) {
    return 1500;
  }
  return static_cast<uint32_t>(milliseconds);
}

Sample sampleAfter(uint32_t requestedMicros, uint32_t dischargeMillis, bool fastRange) {
  digitalWrite(BASE_PIN, LOW);
  digitalWrite(DISCHARGE_PIN, LOW);
  pinMode(DISCHARGE_PIN, OUTPUT);
  delay(dischargeMillis);
  pinMode(DISCHARGE_PIN, INPUT);
  pinMode(MEASURE_PIN, INPUT);

  uint16_t baselineMillivolts = analogReadMilliVolts(MEASURE_PIN);

  if (fastRange) {
    digitalWrite(BASE_PIN, HIGH);
  }

  int64_t start = esp_timer_get_time();
  waitMicros(requestedMicros);
  uint16_t millivolts = analogReadMilliVolts(MEASURE_PIN);
  uint16_t emitterMillivolts = fastRange ? analogReadMilliVolts(EMITTER_PIN) : 0;
  uint32_t elapsedMicros = static_cast<uint32_t>(esp_timer_get_time() - start);
  digitalWrite(BASE_PIN, LOW);

  return {baselineMillivolts, millivolts, emitterMillivolts, elapsedMicros};
}

Measurement measureSingleCapacitance(float &estimatedFarads) {
  for (uint8_t range = 0; range < 2; range++) {
    bool fastRange = range == 1;
    uint32_t chargeTime = MIN_CHARGE_TIME_MICROS;

    while (true) {
      Sample sample = sampleAfter(chargeTime, dischargeTimeMillis(estimatedFarads), fastRange);
      float baselineVolts = sample.baselineMillivolts / 1000.0f;
      float voltage = sample.millivolts / 1000.0f;
      float equivalentResistance;
      float equivalentVoltage;

      if (fastRange) {
        float emitterVolts = sample.emitterMillivolts / 1000.0f;
        if (emitterVolts <= 0.0f) {
          return {MEASUREMENT_ERROR, 0.0f};
        }
        equivalentResistance = (REFERENCE_BIG_OHMS * REFERENCE_SMALL_OHMS) /
                               (REFERENCE_BIG_OHMS + REFERENCE_SMALL_OHMS);
        equivalentVoltage = (SUPPLY_VOLTS / REFERENCE_BIG_OHMS + emitterVolts / REFERENCE_SMALL_OHMS) /
                            (1.0f / REFERENCE_BIG_OHMS + 1.0f / REFERENCE_SMALL_OHMS);
      } else {
        equivalentResistance = REFERENCE_BIG_OHMS;
        equivalentVoltage = SUPPLY_VOLTS;
      }

      float denominator = equivalentVoltage - baselineVolts;
      if (denominator <= 0.0f) {
        return {MEASUREMENT_ERROR, 0.0f};
      }

      float chargeFraction = (voltage - baselineVolts) / denominator;

      if (chargeFraction >= MIN_VOLTAGE_RATIO && chargeFraction <= MAX_VOLTAGE_RATIO) {
        float remainingFraction = 1.0f - chargeFraction;
        float elapsedSeconds = sample.elapsedMicros / 1000000.0f;
        float farads = -elapsedSeconds / (equivalentResistance * logf(remainingFraction));
        estimatedFarads = farads;
        return {MEASUREMENT_OK, farads};
      }

      if (chargeFraction > MAX_VOLTAGE_RATIO) {
        return {CAPACITANCE_TOO_SMALL, 0.0f};
      }

      if (chargeTime >= MAX_CHARGE_TIME_MICROS) {
        if (!fastRange) {
          break;
        }
        return {CAPACITANCE_TOO_LARGE, 0.0f};
      }

      chargeTime = min(chargeTime * 4, MAX_CHARGE_TIME_MICROS);
    }
  }

  return {CAPACITANCE_TOO_LARGE, 0.0f};
}

Measurement measureCapacitance() {
  float estimatedFarads = MAX_ESTIMATED_FARADS;
  float totalFarads = 0.0f;

  for (uint8_t i = 0; i < MEASUREMENT_COUNT; i++) {
    Measurement measurement = measureSingleCapacitance(estimatedFarads);
    if (measurement.status != MEASUREMENT_OK) {
      return measurement;
    }
    totalFarads += measurement.farads;
    estimatedFarads = measurement.farads;
  }

  return {MEASUREMENT_OK, totalFarads / MEASUREMENT_COUNT};
}

float nearestStandardValue(float farads) {
  const float e12Values[] = {1.0f, 1.2f, 1.5f, 1.8f, 2.2f, 2.7f,
                             3.3f, 3.9f, 4.7f, 5.6f, 6.8f, 8.2f};
  float nearest = 0.0f;
  float bestDistance = 1.0f;

  for (int exponent = -12; exponent <= -3; exponent++) {
    float scale = powf(10.0f, exponent);
    for (float base : e12Values) {
      float candidate = base * scale;
      float distance = fabsf(farads - candidate);
      if (distance < bestDistance) {
        bestDistance = distance;
        nearest = candidate;
      }
    }
  }
  return nearest;
}

uint8_t detectDisplayAddress() {
  const uint8_t addresses[] = {0x3C, 0x3D};
  for (uint8_t address : addresses) {
    Wire.beginTransmission(address);
    if (Wire.endTransmission() == 0) {
      return address;
    }
  }
  return 0;
}

void showMessage(const char *line1, const char *line2) {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(0, 0);
  display.println(line1);
  display.drawLine(0, 12, 127, 12, SSD1306_WHITE);
  display.setCursor(0, 24);
  display.println(line2);
  display.display();
}

void showResults(float farads) {
  char value[24];
  char standardValue[24];
  char deviation[24];
  float standardFarads = nearestStandardValue(farads);
  float deviationPercent = 0.0f;

  if (standardFarads > 0.0f) {
    deviationPercent = (farads - standardFarads) / standardFarads * 100.0f;
  }

  if (farads >= 0.000001f) {
    snprintf(value, sizeof(value), "%.2f uF", farads * 1000000.0f);
  } else if (farads >= 0.000000001f) {
    snprintf(value, sizeof(value), "%.2f nF", farads * 1000000000.0f);
  } else {
    snprintf(value, sizeof(value), "%.0f pF", farads * 1000000000000.0f);
  }

  if (standardFarads >= 0.000001f) {
    snprintf(standardValue, sizeof(standardValue), "%.4g uF", standardFarads * 1000000.0f);
  } else if (standardFarads >= 0.000000001f) {
    snprintf(standardValue, sizeof(standardValue), "%.4g nF", standardFarads * 1000000000.0f);
  } else {
    snprintf(standardValue, sizeof(standardValue), "%.4g pF", standardFarads * 1000000000000.0f);
  }

  snprintf(deviation, sizeof(deviation), "Ecart E12 : %+.1f %%", deviationPercent);

  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(0, 0);
  display.println("Capacimetre");
  display.drawLine(0, 12, 127, 12, SSD1306_WHITE);
  display.setTextSize(2);
  display.setCursor(0, 16);
  display.println(value);
  display.setTextSize(1);
  display.setCursor(0, 34);
  display.print("Standard : ");
  display.println(standardValue);
  display.setCursor(0, 44);
  display.println(deviation);
  display.setCursor(0, 54);
  display.println("Plage : auto");
  display.display();

  Serial.print("Moyenne : ");
  Serial.println(value);
  Serial.print("Standard : ");
  Serial.println(standardValue);
  Serial.println(deviation);
  Serial.println("Plage : auto");
}

void setup() {
  Serial.begin(115200);
  digitalWrite(BASE_PIN, LOW);
  pinMode(BASE_PIN, OUTPUT);
  digitalWrite(DISCHARGE_PIN, LOW);
  pinMode(DISCHARGE_PIN, INPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(MEASURE_PIN, ADC_11db);
  analogSetPinAttenuation(EMITTER_PIN, ADC_11db);
  pinMode(MEASURE_PIN, INPUT);
  pinMode(EMITTER_PIN, INPUT);
  Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);

  uint8_t address = detectDisplayAddress();
  if (address == 0 || !display.begin(SSD1306_SWITCHCAPVCC, address)) {
    Serial.println("SSD1306 introuvable");
    while (true) {
      delay(1000);
    }
  }

  showMessage("Capacimetre", "Initialisation...");
}

void loop() {
  showMessage("Mesure en cours", "3 mesures...");
  Measurement measurement = measureCapacitance();

  if (measurement.status == MEASUREMENT_OK) {
    showResults(measurement.farads);
  } else if (measurement.status == CAPACITANCE_TOO_SMALL) {
    showMessage("Trop petit", "Moins de ~5 pF");
    Serial.println("Capacite trop petite");
  } else if (measurement.status == CAPACITANCE_TOO_LARGE) {
    showMessage("Trop grand", "Plus de ~900 uF");
    Serial.println("Capacite trop grande");
  } else {
    showMessage("Erreur", "Verification montage");
    Serial.println("Erreur de mesure");
  }

  delay(5000);
}
