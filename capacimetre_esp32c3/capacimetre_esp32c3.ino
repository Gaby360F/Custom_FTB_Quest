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
constexpr uint8_t ESR_EMITTER_PIN = 0;
constexpr uint8_t ESR_BASE_PIN = 5;
constexpr uint8_t ESR_DISCHARGE_PIN = 6;
constexpr uint32_t REFERENCE_RESISTOR_OHMS = 100000;
constexpr uint32_t SUPPLY_MILLIVOLTS = 3300;
constexpr uint32_t MIN_CHARGE_TIME_MICROS = 100;
constexpr uint32_t MAX_CHARGE_TIME_MICROS = 15000000;
constexpr float MIN_VOLTAGE_RATIO = 0.15f;
constexpr float MAX_VOLTAGE_RATIO = 0.85f;
constexpr uint8_t MEASUREMENT_COUNT = 3;
constexpr float ESR_EMITTER_RESISTOR_OHMS = 33.0f;
constexpr float DISCHARGE_RESISTOR_OHMS = 253.0f;
constexpr float ESR_LEAD_RESISTANCE_OHMS = 0.05f;
constexpr float ESR_MIN_CURRENT_AMPS = 0.001f;
constexpr uint16_t ESR_SAMPLE_COUNT = 128;
constexpr float ESR_MIN_CAPACITANCE_FARADS = 0.00001f;
constexpr uint32_t ESR_DISCHARGE_TIME_MILLIS = 50;
constexpr float MAX_ESTIMATED_FARADS = 0.001f;

struct Sample {
  uint16_t millivolts;
  uint32_t elapsedMicros;
};

enum MeasurementStatus {
  MEASUREMENT_OK,
  CAPACITANCE_TOO_SMALL,
  CAPACITANCE_TOO_LARGE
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

Sample sampleAfter(uint32_t requestedMicros, uint32_t dischargeMillis) {
  digitalWrite(ESR_DISCHARGE_PIN, LOW);
  pinMode(ESR_DISCHARGE_PIN, OUTPUT);
  delay(dischargeMillis);
  pinMode(ESR_DISCHARGE_PIN, INPUT);
  pinMode(MEASURE_PIN, INPUT);

  int64_t start = esp_timer_get_time();
  waitMicros(requestedMicros);
  uint16_t millivolts = analogReadMilliVolts(MEASURE_PIN);
  uint32_t elapsedMicros = static_cast<uint32_t>(esp_timer_get_time() - start);
  return {millivolts, elapsedMicros};
}

Measurement measureSingleCapacitance(float &estimatedFarads) {
  uint32_t chargeTime = MIN_CHARGE_TIME_MICROS;
  digitalWrite(ESR_BASE_PIN, LOW);

  while (true) {
    Sample sample = sampleAfter(chargeTime, dischargeTimeMillis(estimatedFarads));
    float ratio = sample.millivolts / static_cast<float>(SUPPLY_MILLIVOLTS);
    float elapsedSeconds = sample.elapsedMicros / 1000000.0f;

    if (ratio >= MIN_VOLTAGE_RATIO && ratio <= MAX_VOLTAGE_RATIO) {
      float farads = -elapsedSeconds /
                     (static_cast<float>(REFERENCE_RESISTOR_OHMS) * logf(1.0f - ratio));
      estimatedFarads = farads;
      return {MEASUREMENT_OK, farads};
    }

    if (ratio > MAX_VOLTAGE_RATIO) {
      return {CAPACITANCE_TOO_SMALL, 0.0f};
    }

    if (chargeTime >= MAX_CHARGE_TIME_MICROS) {
      return {CAPACITANCE_TOO_LARGE, 0.0f};
    }

    chargeTime = min(chargeTime * 4, MAX_CHARGE_TIME_MICROS);
  }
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

float measureEsr(float capacitanceFarads) {
  digitalWrite(ESR_BASE_PIN, LOW);
  digitalWrite(ESR_DISCHARGE_PIN, LOW);
  pinMode(ESR_DISCHARGE_PIN, OUTPUT);
  delay(dischargeTimeMillis(capacitanceFarads));
  pinMode(ESR_DISCHARGE_PIN, INPUT);

  int64_t deltaMillivoltSum = 0;
  int64_t emitterResistorMillivoltSum = 0;
  uint32_t pulseMicrosSum = 0;
  uint16_t validSamples = 0;

  for (uint16_t i = 0; i < ESR_SAMPLE_COUNT; i++) {
    digitalWrite(ESR_BASE_PIN, LOW);
    digitalWrite(ESR_DISCHARGE_PIN, LOW);
    pinMode(ESR_DISCHARGE_PIN, OUTPUT);
    delay(ESR_DISCHARGE_TIME_MILLIS);
    pinMode(ESR_DISCHARGE_PIN, INPUT);
    delayMicroseconds(10);

    uint16_t baselineMillivolts = analogReadMilliVolts(MEASURE_PIN);

    int64_t start = esp_timer_get_time();
    digitalWrite(ESR_BASE_PIN, HIGH);
    delayMicroseconds(1);
    int64_t readStart = esp_timer_get_time();
    uint16_t emitterMillivolts = analogReadMilliVolts(ESR_EMITTER_PIN);
    uint16_t pulseMillivolts = analogReadMilliVolts(MEASURE_PIN);
    int64_t readEnd = esp_timer_get_time();
    digitalWrite(ESR_BASE_PIN, LOW);

    int32_t resistorMillivolts = static_cast<int32_t>(emitterMillivolts) - pulseMillivolts;
    if (resistorMillivolts > 0) {
      deltaMillivoltSum += static_cast<int32_t>(pulseMillivolts) - baselineMillivolts;
      emitterResistorMillivoltSum += resistorMillivolts;
      pulseMicrosSum += static_cast<uint32_t>((readStart + readEnd) / 2 - start);
      validSamples++;
    }
  }

  digitalWrite(ESR_BASE_PIN, LOW);
  pinMode(ESR_DISCHARGE_PIN, INPUT);

  if (validSamples == 0) {
    return -2.0f;
  }

  float deltaVolts = static_cast<float>(deltaMillivoltSum) /
                     (static_cast<float>(validSamples) * 1000.0f);
  float resistorVolts = static_cast<float>(emitterResistorMillivoltSum) /
                        (static_cast<float>(validSamples) * 1000.0f);
  float pulseSeconds = pulseMicrosSum /
                       (static_cast<float>(validSamples) * 1000000.0f);
  float currentAmps = resistorVolts / ESR_EMITTER_RESISTOR_OHMS;

  if (currentAmps < ESR_MIN_CURRENT_AMPS) {
    return -2.0f;
  }

  float esrOhms = deltaVolts / currentAmps -
                  pulseSeconds / capacitanceFarads -
                  ESR_LEAD_RESISTANCE_OHMS;
  return esrOhms > 0.0f ? esrOhms : -2.0f;
}

const char *estimateDielectric(float esrOhms) {
  if (esrOhms <= 0.0f) {
    return "Type : inconnu";
  }
  if (esrOhms < 0.1f) {
    return "Film/cer. prob.";
  }
  if (esrOhms < 5.0f) {
    return "Electrolytique prob.";
  }
  return "Electrolytique use";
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

void showResults(float farads, float esrOhms) {
  char value[24];
  char standardValue[24];
  char esrValue[24];
  float standardFarads = nearestStandardValue(farads);
  const char *dielectric = estimateDielectric(esrOhms);

  if (farads >= 0.000001f) {
    snprintf(value, sizeof(value), "%.2f uF", farads * 1000000.0f);
    snprintf(standardValue, sizeof(standardValue), "%.4g uF", standardFarads * 1000000.0f);
  } else if (farads >= 0.000000001f) {
    snprintf(value, sizeof(value), "%.2f nF", farads * 1000000000.0f);
    snprintf(standardValue, sizeof(standardValue), "%.4g nF", standardFarads * 1000000000.0f);
  } else {
    snprintf(value, sizeof(value), "%.0f pF", farads * 1000000000000.0f);
    snprintf(standardValue, sizeof(standardValue), "%.4g pF", standardFarads * 1000000000000.0f);
  }

  if (esrOhms >= 0.0f) {
    snprintf(esrValue, sizeof(esrValue), "ESR : %.2f ohm", esrOhms);
  } else if (esrOhms == -1.0f) {
    snprintf(esrValue, sizeof(esrValue), "ESR : C < 10 uF");
  } else {
    snprintf(esrValue, sizeof(esrValue), "ESR : non dispo");
  }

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
  display.println(esrValue);
  display.setCursor(0, 54);
  display.println(dielectric);
  display.display();

  Serial.print("Moyenne : ");
  Serial.println(value);
  Serial.print("Standard : ");
  Serial.println(standardValue);
  Serial.println(esrValue);
  Serial.println(dielectric);
}

void setup() {
  Serial.begin(115200);
  digitalWrite(ESR_BASE_PIN, LOW);
  pinMode(ESR_BASE_PIN, OUTPUT);
  digitalWrite(ESR_DISCHARGE_PIN, LOW);
  pinMode(ESR_DISCHARGE_PIN, INPUT);
  analogReadResolution(12);
  analogSetPinAttenuation(MEASURE_PIN, ADC_11db);
  analogSetPinAttenuation(ESR_EMITTER_PIN, ADC_11db);
  pinMode(MEASURE_PIN, INPUT);
  pinMode(ESR_EMITTER_PIN, INPUT);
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
    float esrOhms = -1.0f;
    if (measurement.farads >= ESR_MIN_CAPACITANCE_FARADS) {
      showMessage("Mesure ESR", "Patientez...");
      esrOhms = measureEsr(measurement.farads);
    }
    showResults(measurement.farads, esrOhms);
  } else if (measurement.status == CAPACITANCE_TOO_SMALL) {
    showMessage("Trop petit", "Moins de ~1 nF");
    Serial.println("Capacite trop petite");
  } else {
    showMessage("Trop grand", "Plus de ~900 uF");
    Serial.println("Capacite trop grande");
  }

  delay(5000);
}
