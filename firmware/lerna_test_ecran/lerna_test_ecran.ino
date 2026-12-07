// Lerna - test ecran 1.8" cu 8 pini (ST7735, 128x160) + butoane
// Placa: ESP32 cu USB-C, 30 de pini (CH340C). In Arduino IDE: "ESP32 Dev Module".
//
// Legaturi ecran -> ESP32:
//   GND -> GND      VCC -> 3V3      SCK -> 18      SDA -> 23
//   RES -> 22       DC  -> 4        CS  -> 5       BL  -> 21
// Butoane (fiecare intre pin si GND, fara rezistente):
//   sus D33, jos D19, stanga D13, dreapta D14, A D27, B D16 (asa scrie pe placa ta)
//
// Monitor serial la 115200. Comenzi (scrii litera si Enter):
//   1 / 2 / 3  = alt tip de ecran (black / green / red tab), daca vezi culori gresite sau dungi pe margini
//   o          = roteste imaginea cu 180 de grade
//   t          = reia testul de culori
//   l          = lumina ecranului: 100% -> 50% -> 10%

#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ST7735.h>

// ---- pini ----
const int PIN_SCK = 18, PIN_SDA = 23, PIN_CS = 5, PIN_DC = 4, PIN_RES = 22, PIN_BL = 21;

struct Btn { const char *nume; int pin; int x, y, w, h; bool rotund; };
// pozitiile de pe ecran imita fata carcasei: crucea stanga, B si A in dreapta
Btn btns[] = {
  {"SUS", 33, 30, 62, 22, 18, false},
  {"JOS", 19, 30, 100, 22, 18, false},
  {"ST", 13, 6, 81, 22, 18, false},
  {"DR", 14, 54, 81, 22, 18, false},
  {"B", 16, 100, 90, 14, 0, true},
  {"A", 27, 136, 76, 14, 0, true},
};
const int NB = sizeof(btns) / sizeof(btns[0]);

Adafruit_ST7735 tft(&SPI, PIN_CS, PIN_DC, PIN_RES);

uint8_t tab = INITR_BLACKTAB;
uint8_t rot = 1;             // peisaj; 3 = peisaj intors
int lumina = 255;
bool apasat[NB];
uint32_t tCadru = 0;

const uint16_t LERNA = 0x2D7F;   // albastru deschis
const uint16_t GRI = 0x4208;

void setLumina(int v) {
  lumina = v;
  ledcWrite(PIN_BL, v);
}

void initEcran() {
  tft.initR(tab);
  tft.setRotation(rot);
  tft.fillScreen(ST77XX_BLACK);
}

const char *numeTab() {
  return tab == INITR_BLACKTAB ? "black" : tab == INITR_GREENTAB ? "green" : "red";
}

void centrat(const char *s, int y, uint8_t marime, uint16_t c) {
  int16_t x1, y1; uint16_t w, h;
  tft.setTextSize(marime);
  tft.getTextBounds(s, 0, 0, &x1, &y1, &w, &h);
  tft.setCursor((tft.width() - w) / 2, y);
  tft.setTextColor(c);
  tft.print(s);
}

void ecranCuloare(uint16_t fundal, const char *nume, uint16_t text) {
  tft.fillScreen(fundal);
  centrat(nume, 56, 2, text);
  delay(900);
}

// 1) culori pline: verifici ca ROSU e rosu, nu albastru
// 2) rama de 1 pixel: trebuie sa se vada pe toate cele 4 margini, fara dungi colorate
// 3) sageata: trebuie sa arate spre partea de sus a carcasei
void testCulori() {
  ecranCuloare(ST77XX_RED, "ROSU", ST77XX_WHITE);
  ecranCuloare(ST77XX_GREEN, "VERDE", ST77XX_BLACK);
  ecranCuloare(ST77XX_BLUE, "ALBASTRU", ST77XX_WHITE);
  ecranCuloare(ST77XX_WHITE, "ALB", ST77XX_BLACK);
  ecranCuloare(ST77XX_BLACK, "NEGRU", ST77XX_WHITE);

  // degrade: trebuie sa fie lin, fara benzi sarite
  for (int x = 0; x < tft.width(); x++) {
    uint8_t v = x * 255 / (tft.width() - 1);
    tft.drawFastVLine(x, 0, 32, tft.color565(v, 0, 0));
    tft.drawFastVLine(x, 32, 32, tft.color565(0, v, 0));
    tft.drawFastVLine(x, 64, 32, tft.color565(0, 0, v));
    tft.drawFastVLine(x, 96, 32, tft.color565(v, v, v));
  }
  delay(1500);

  tft.fillScreen(ST77XX_BLACK);
  tft.drawRect(0, 0, tft.width(), tft.height(), ST77XX_WHITE);
  tft.fillRect(0, 0, 6, 6, ST77XX_RED);                                 // colt stanga sus = rosu
  tft.fillRect(tft.width() - 6, tft.height() - 6, 6, 6, ST77XX_GREEN);  // colt dreapta jos = verde
  int cx = tft.width() / 2;
  tft.fillTriangle(cx, 14, cx - 16, 40, cx + 16, 40, LERNA);
  tft.fillRect(cx - 5, 40, 10, 22, LERNA);
  centrat("SUS", 70, 2, ST77XX_WHITE);
  char s[40];
  snprintf(s, sizeof(s), "%dx%d  tab %s  rot %d", tft.width(), tft.height(), numeTab(), rot);
  centrat(s, 100, 1, ST77XX_YELLOW);
  centrat("rama alba pe toate marginile?", 112, 1, GRI | 0x8410);
  delay(3000);

  // lumina: scade si urca inapoi
  for (int v = 255; v >= 10; v -= 5) { setLumina(v); delay(8); }
  for (int v = 10; v <= 255; v += 5) { setLumina(v); delay(8); }
  setLumina(255);
}

void desenBtn(int i, bool on) {
  Btn &b = btns[i];
  uint16_t fond = on ? (b.nume[0] == 'A' && !b.nume[1] ? ST77XX_RED : LERNA) : ST77XX_BLACK;
  uint16_t text = on ? ST77XX_BLACK : ST77XX_WHITE;
  if (on && b.nume[0] == 'B' && !b.nume[1]) { fond = ST77XX_WHITE; }
  tft.setTextSize(1);
  if (b.rotund) {
    tft.fillCircle(b.x, b.y, b.w, fond);
    tft.drawCircle(b.x, b.y, b.w, ST77XX_WHITE);
    tft.setTextColor(text);
    tft.setCursor(b.x - 2, b.y - 3);
  } else {
    tft.fillRoundRect(b.x, b.y, b.w, b.h, 3, fond);
    tft.drawRoundRect(b.x, b.y, b.w, b.h, 3, ST77XX_WHITE);
    tft.setTextColor(text);
    tft.setCursor(b.x + (b.w - 6 * strlen(b.nume)) / 2, b.y + 5);
  }
  tft.print(b.nume);
}

void ecranButoane() {
  tft.fillScreen(ST77XX_BLACK);
  tft.fillRect(0, 0, tft.width(), 20, LERNA);
  tft.setTextSize(2);
  tft.setTextColor(ST77XX_BLACK);
  tft.setCursor(6, 3);
  tft.print("Lerna");
  tft.setTextSize(1);
  tft.setCursor(72, 7);
  tft.print("test ecran");
  tft.setTextColor(GRI | 0x8410);
  tft.setCursor(4, 26);
  tft.print("apasa butoanele:");
  for (int i = 0; i < NB; i++) { apasat[i] = false; desenBtn(i, false); }
}

void comenzi() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '1' || c == '2' || c == '3') {
      tab = c == '1' ? INITR_BLACKTAB : c == '2' ? INITR_GREENTAB : INITR_REDTAB;
      Serial.printf("tab %s\n", numeTab());
      initEcran(); testCulori(); ecranButoane();
    } else if (c == 'o') {
      rot = rot == 1 ? 3 : 1;
      Serial.printf("rotatie %d\n", rot);
      tft.setRotation(rot); testCulori(); ecranButoane();
    } else if (c == 't') {
      testCulori(); ecranButoane();
    } else if (c == 'l') {
      setLumina(lumina > 200 ? 128 : lumina > 100 ? 25 : 255);
      Serial.printf("lumina %d%%\n", lumina * 100 / 255);
    }
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\nLerna test ecran. Comenzi: 1/2/3 tip ecran, o rotire, t test, l lumina");

  for (int i = 0; i < NB; i++) pinMode(btns[i].pin, INPUT_PULLUP);

  ledcAttach(PIN_BL, 5000, 8);   // lumina ecranului cu PWM
  setLumina(255);

  // SPI fara MISO: pinul 19 ramane liber pentru butonul "jos"
  SPI.begin(PIN_SCK, -1, PIN_SDA, -1);
  tft.setSPISpeed(8000000);   // 8 MHz: sigur pe fire Dupont lungi
  initEcran();

  centrat("Lerna", 40, 3, LERNA);
  centrat("terminal de studiu", 75, 1, ST77XX_WHITE);
  centrat("test ecran + butoane", 90, 1, GRI | 0x8410);
  delay(2000);

  testCulori();
  ecranButoane();
  Serial.println("Gata. Apasa butoanele.");
}

void loop() {
  comenzi();

  for (int i = 0; i < NB; i++) {
    bool on = digitalRead(btns[i].pin) == LOW;
    if (on != apasat[i]) {
      apasat[i] = on;
      desenBtn(i, on);
      Serial.printf("%s %s (GPIO %d)\n", btns[i].nume, on ? "apasat" : "liber", btns[i].pin);
    }
  }

  // secundele in colt: daca numara, ESP32 merge

  if (millis() - tCadru >= 1000) {
    tCadru = millis();
    tft.fillRect(112, 26, 48, 8, ST77XX_BLACK);
    tft.setTextSize(1);
    tft.setTextColor(GRI | 0x8410);
    tft.setCursor(112, 26);
    tft.printf("%lus", millis() / 1000);
  }
  delay(10);
}
