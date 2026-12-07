// ESP32 ca voltmetru pentru reglarea LM2596 (fara multimetru)
// LM OUT+ -> 10k -> nod -> 2,2k -> minus ; nod -> D34. LM OUT- pe minus (comun cu ESP).
// Calibrare: pune capatul liber al lui 10k pe 3V3 si tine A (D27) 1 s -> ecranul trebuie sa arate 3,30 V.
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>
#include <Preferences.h>
Adafruit_ST7735 tft(&SPI, 5, 4, 22);
Preferences pref;
const float DIV = (10.0 + 2.2) / 2.2;   // 5,545
float corr = 1.0;

float citeste() {
  uint32_t s = 0;
  for (int i = 0; i < 64; i++) { s += analogReadMilliVolts(34); delayMicroseconds(300); }
  return (s / 64.0) / 1000.0 * DIV * corr;
}

void setup() {
  Serial.begin(115200);
  pinMode(27, INPUT_PULLUP);
  analogSetPinAttenuation(34, ADC_11db);
  pref.begin("volt", false); corr = pref.getFloat("corr", 1.0);
  SPI.begin(18, -1, 23, -1); tft.setSPISpeed(8000000); tft.initR(INITR_BLACKTAB); tft.setRotation(1);
  tft.fillScreen(ST77XX_BLACK); tft.setTextColor(ST77XX_WHITE); tft.setTextSize(1);
  tft.setCursor(4, 4); tft.print("VOLTMETRU LM2596  tinta 5,00");
  Serial.printf("voltmetru, corectie %.3f\n", corr);
}

void loop() {
  float v = citeste();
  if (digitalRead(27) == LOW) {            // calibrare pe 3V3
    delay(1000);
    if (digitalRead(27) == LOW && v > 2.5 && v < 4.2) {
      corr = corr * 3.30 / v; pref.putFloat("corr", corr);
      Serial.printf("CALIBRAT, corectie %.3f\n", corr);
      tft.fillRect(0, 110, 160, 18, ST77XX_BLACK); tft.setCursor(4, 112); tft.print("calibrat pe 3,30 V");
      v = citeste();
    }
  }
  uint16_t c = (v >= 4.95 && v <= 5.10) ? ST77XX_GREEN : (v > 5.3 ? ST77XX_RED : ST77XX_YELLOW);
  tft.fillRect(0, 30, 160, 70, ST77XX_BLACK);
  tft.setTextColor(c); tft.setTextSize(4); tft.setCursor(14, 40);
  tft.printf("%.2fV", v);
  tft.setTextSize(1); tft.setTextColor(ST77XX_WHITE); tft.setCursor(4, 86);
  if (v > 5.3) tft.print("prea mult: suruba invers");
  else if (v < 4.95 && v > 0.3) tft.print("prea putin: mai rasuceste");
  else if (v >= 4.95) tft.print("BUN, opreste-te");
  else tft.print("nu vine nimic pe OUT+");
  Serial.printf("%.2f V\n", v);
  delay(300);
}
