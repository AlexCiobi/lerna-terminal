// Tester de scurt fara multimetru. ADAPTORUL 12 V SCOS din priza si din mufa!
// 3V3 -> 10k -> nod ; nod -> D34 ; nod -> fir sonda (capat liber). Minusul ESP e comun cu minusul mufei (prin LM IN-/OUT-).
// Atingi cu sonda un punct: arata rezistenta lui fata de minus. 0 = SCURT.
#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>
Adafruit_ST7735 tft(&SPI, 5, 4, 22);
const float RP = 10000.0, VCC = 3.30;

void setup() {
  Serial.begin(115200);
  analogSetPinAttenuation(34, ADC_11db);
  SPI.begin(18, -1, 23, -1); tft.setSPISpeed(8000000); tft.initR(INITR_BLACKTAB); tft.setRotation(1);
  tft.fillScreen(ST77XX_BLACK); tft.setTextColor(ST77XX_WHITE); tft.setTextSize(1);
  tft.setCursor(4, 4); tft.print("TEST SCURT  (fara 12 V!)");
}

void loop() {
  uint32_t s = 0;
  for (int i = 0; i < 64; i++) { s += analogReadMilliVolts(34); delayMicroseconds(300); }
  float v = s / 64.0 / 1000.0;
  float r = (v >= VCC - 0.05) ? 1e9 : RP * v / (VCC - v);
  const char* t; uint16_t c;
  if (v < 0.12)       { t = "SCURT";   c = ST77XX_RED; }
  else if (r < 2000)  { t = "MIC";     c = ST77XX_YELLOW; }
  else if (v > 3.15)  { t = "IN AER";  c = ST77XX_WHITE; }
  else                { t = "OK";      c = ST77XX_GREEN; }
  tft.fillRect(0, 24, 160, 90, ST77XX_BLACK);
  tft.setTextColor(c); tft.setTextSize(4); tft.setCursor(8, 40); tft.print(t);
  tft.setTextSize(2); tft.setTextColor(ST77XX_WHITE); tft.setCursor(8, 90);
  if (r > 1e8) tft.print("deschis"); else if (r < 1000) tft.printf("~%d ohm", (int)r); else tft.printf("~%.1fk", r / 1000);
  Serial.printf("%s  %.3f V  ~%.0f ohm\n", t, v, r);
  delay(250);
}
