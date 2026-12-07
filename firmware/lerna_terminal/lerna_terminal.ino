#include "lerna.h"
// Lerna - terminalul: fata cu ochi, ceas in repaus, meniu cu jocuri
// Placa: ESP32 Dev Module. Ecran KMR-1.8 (ST7735): SCL 18, SDA 23, CS 5, A0 4, RESET 22.
// Butoane intre pin si GND: sus D14, jos D13, stanga D33, dreapta D19, A D27, B D16.
// SUS e blocat de lipici: tii apasat JOS cam 0,3 s = SUS.
// Microfon MAX9814 pe D32: un sunet tare face ochii mari si trezeste ceasul.
//
// Fata: A tinut = vorbesti cu Lerna (serverul de pe Mac, AI-ul de pe PC), B = jocuri,
// stanga/dreapta = se uita intr-acolo, sus/jos = se bucura. Fara server, A deschide tot jocurile.
// Crucea apasa uneori doua butoane deodata (JOS + STANGA): conteaza doar prima directie apasata.
// Dupa 20 s fara nimic adoarme si arata ceasul. Orice buton il trezeste.
// Ora: la urcare ia ora compilarii; pe Serial (115200) "T<epoch>" o potriveste exact
// (vezi seteaza_ora.sh). O tine minte la fiecare 5 minute, ca sa nu plece de la zero.

#include "secrets.h"

const int PIN_SCK = 18, PIN_SDA = 23, PIN_CS = 5, PIN_DC = 4, PIN_RES = 22, PIN_BL = 21, PIN_MIC = 32;
Adafruit_ST7735 tft(&SPI, PIN_CS, PIN_DC, PIN_RES);
GFXcanvas16 *cv;   // tot ecranul desenat in memorie, trimis dintr-o data (fara palpaiala)
Preferences mem;

// Paleta de pe site / din simulator (sim/src/styles.css). Ecranul are rosu si albastru inversate (BGR):
// se corecteaza in setup() din registrul MADCTL, deci culorile de aici sunt cele adevarate.
const uint16_t NEGRU = ST77XX_BLACK, ALB = ST77XX_WHITE;
const uint16_t FUNDAL = 0x0882;      // --lcd-bg #0e1116
const uint16_t INK = 0xF79D;         // --lcd-ink #f4f1ea
const uint16_t AMBER = 0xFDA8;       // --amber #ffb547 (logo "lerna", titluri)
const uint16_t MINT = 0x5F36;        // --mint #5ee6b0 (unda vocii, timer)
const uint16_t ROZ = 0xFBD2;         // --rose #ff7a90
const uint16_t SKY = 0x7E3F;         // --sky #7cc4ff (explicatii, formule)
const uint16_t GRI_STATUS = 0x8C94;  // #8b93a3
const uint16_t GRI_HINT = 0x5B2E;    // #5d6575
const uint16_t GRI_DATA = 0x9D15;    // #9aa3ad
const uint16_t INEL = 0x2146;        // #232a36
const uint16_t LINIE = 0x2167;       // #262c38
const uint16_t TEXT_CORP = 0xEF5C;   // #ece8e0
const uint16_t BANDA = FUNDAL, PE_PORT = FUNDAL, OBRAZ = ROZ, ROSU_BTN = ROZ, PORT_INCHIS = SKY;
// culorile jocurilor, in aceeasi paleta
const uint16_t GRI = GRI_STATUS, GRI_INCHIS = 0x2945, CREM = INK;
const uint16_t LERNA = AMBER, VERDE = MINT, ROSU = 0xD9A7, GALBEN = 0xFEA0, MOV = SKY;
const int W = 160, H = 128;

enum Stare { FATA, CEAS, MENIU, QUIZ, SNAKE, REACTIE, SAH, FLAPPY, SERVER };
Stare stare = FATA;
uint32_t tActiv;   // ultima apasare
extern bool wsOk, wifiOk;   // definite in voce.ino
extern WebSocketsClient ws;
extern String urmAlarma;
extern int nGl;
extern bool muzActiv;           // sunet.ino
extern volatile float volum;
extern volatile uint32_t isrN;
extern volatile bool voceFlush;
extern StreamBufferHandle_t sbVoce;
extern const int SR;
extern JsonDocument muzEcran;
uint16_t bgPx(int x, int y);   // ecran.ino

// ---------------- butoane ----------------
enum { SUS, JOS, ST, DR, BA, BB, NB };
//                    SUS JOS ST  DR  A   B
const int PINI[NB] = {14, 13, 33, 19, 27, 16};
bool tinut[NB], apasat[NB];
uint32_t tSchimb[NB];
const uint32_t JOS_LUNG = 280;   // ms; cat tii JOS ca sa fie SUS
uint32_t tJos;
bool josAsteapta;

int dirActiva = -1;
volatile int apasaFals = -1;   // "K<0-5>" pe Serial: apasa un buton (sus jos stanga dreapta A B), pentru teste   // directia apasata acum; celelalte se ignora pana se elibereaza

bool citesteButoane() {
  bool ceva = false;
  for (int i = 0; i < NB; i++) {
    apasat[i] = false;
    if (i == SUS || i == JOS) { tinut[i] = false; continue; }   // pinii stricati nu se mai citesc deloc (nici ca „clic” la Flappy)
    bool on = digitalRead(PINI[i]) == LOW;
    if (on != tinut[i] && millis() - tSchimb[i] > 25) {
      tSchimb[i] = millis();
      tinut[i] = on;
      if (on) apasat[i] = true;
    }
  }
  // 4 dec: SUS (D14) e lipit si JOS (D13) si-a rupt firul de minus. Pinii lor nu mai conteaza:
  // STANGA tinut = JOS, DREAPTA tinut = SUS (dupa 0,28 s, apoi se repeta la 0,3 s cat tii);
  // STANGA / DREAPTA scurt = stanga / dreapta, la eliberare.
  static bool ast[2], lung[2];
  static uint32_t tAp[2], tRep[2];
  for (int k = 0; k < 2; k++) {
    int b = k ? DR : ST, alt = k ? SUS : JOS;
    if (apasat[b]) { apasat[b] = false; ast[k] = true; lung[k] = false; tAp[k] = millis(); }
    if (!ast[k]) continue;
    if (!tinut[b]) { ast[k] = false; if (!lung[k]) apasat[b] = true; }
    else if (!lung[k] && millis() - tAp[k] >= JOS_LUNG) { lung[k] = true; apasat[alt] = true; tRep[k] = millis(); }
    else if (lung[k] && millis() - tRep[k] >= 300) { apasat[alt] = true; tRep[k] = millis(); }
  }
  if (apasaFals >= 0 && apasaFals < NB) { apasat[apasaFals] = true; apasaFals = -1; }
  static const char *NUME[NB] = {"SUS", "JOS", "STANGA", "DREAPTA", "A", "B"};
  for (int i = 0; i < NB; i++) if (apasat[i]) Serial.printf("buton %s\n", NUME[i]);
  // ce vad pinii crucii, la fiecare schimbare (pentru diagnosticul crucii)
  static uint8_t prec = 0xFF;
  uint8_t acum = 0;
  for (int i = 0; i < NB; i++) acum |= (digitalRead(PINI[i]) == LOW) << i;
  if (acum != prec) { prec = acum; Serial.printf("pini: SUS(D14)=%d JOS(D13)=%d STANGA(D33)=%d DREAPTA(D19)=%d A=%d B=%d\n", acum & 1, (acum >> 1) & 1, (acum >> 2) & 1, (acum >> 3) & 1, (acum >> 4) & 1, (acum >> 5) & 1); }
  for (int i = 0; i < NB; i++) ceva |= apasat[i];
  if (ceva) tActiv = millis();
  return ceva;
}

// ---------------- desen ----------------
void text(const char *s, int x, int y, uint16_t c, uint8_t m = 1) {
  tft.setTextSize(m); tft.setTextColor(c); tft.setCursor(x, y); tft.print(s);
}
void centrat(const char *s, int y, uint16_t c, uint8_t m = 1) {
  int16_t x1, y1; uint16_t w, h;
  tft.setFont(); tft.setTextSize(m); tft.getTextBounds(s, 0, 0, &x1, &y1, &w, &h);
  text(s, (W - w) / 2, y, c, m);
}
void antet(const char *titlu, uint16_t c) {
  tft.fillRect(0, 0, W, 16, c);
  text(titlu, 5, 4, NEGRU, 1);
}
int scrieRupt(const char *s, int x, int y, int lat, uint16_t c) {
  char rand[32]; int n = strlen(s), i = 0;
  while (i < n) {
    int lung = min(lat, n - i);
    if (i + lung < n) { int k = lung; while (k > 0 && s[i + k] != ' ') k--; if (k > 0) lung = k; }
    memcpy(rand, s + i, lung); rand[lung] = 0;
    text(rand, x, y, c); y += 11; i += lung;
    while (s[i] == ' ') i++;
  }
  return y;
}
// trimite o bucata din canvas pe ecran
void trimite(int x, int y, int w, int h) {
  uint16_t *b = cv->getBuffer();
  tft.startWrite();
  tft.setAddrWindow(x, y, w, h);
  for (int r = 0; r < h; r++) tft.writePixels(b + (y + r) * W + x, w);
  tft.endWrite();
}
void cvCentrat(const char *s, int y, uint16_t c) {
  int16_t x1, y1; uint16_t w, h;
  cv->setFont(); cv->setTextSize(1); cv->getTextBounds(s, 0, 0, &x1, &y1, &w, &h);
  cv->setTextColor(c); cv->setCursor((W - w) / 2, y); cv->print(s);
}

void cvText(const char *s, int x, int y, uint16_t c, uint8_t m = 1) {
  cv->setFont(); cv->setTextSize(m); cv->setTextColor(c); cv->setCursor(x, y); cv->print(s);
}
int cvRupt(const char *s, int x, int y, int lat, uint16_t c) {
  char rand[40]; int n = strlen(s), i = 0;
  while (i < n) {
    int lung = min(lat, n - i);
    if (i + lung < n) { int k = lung; while (k > 0 && s[i + k] != ' ') k--; if (k > 0) lung = k; }
    memcpy(rand, s + i, lung); rand[lung] = 0;
    cvText(rand, x, y, c); y += 10; i += lung;
    while (s[i] == ' ') i++;
  }
  return y;
}

// ---------------- ora ----------------
const char *ZILE[] = {"duminica", "luni", "marti", "miercuri", "joi", "vineri", "sambata"};
const char *LUNI[] = {"ianuarie", "februarie", "martie", "aprilie", "mai", "iunie", "iulie", "august", "septembrie", "octombrie", "noiembrie", "decembrie"};
uint32_t tSalvat;
bool diagMic = false;
uint32_t tinutFalsPana = 0;   // A tinut din Serial, pentru test

time_t oraCompilare() {
  const char *m = "JanFebMarAprMayJunJulAugSepOctNovDec";
  char luna[4]; int d, y, hh, mm, ss;
  sscanf(__DATE__, "%3s %d %d", luna, &d, &y);
  sscanf(__TIME__, "%d:%d:%d", &hh, &mm, &ss);
  tm t = {};
  t.tm_year = y - 1900; t.tm_mon = (strstr(m, luna) - m) / 3; t.tm_mday = d;
  t.tm_hour = hh; t.tm_min = mm; t.tm_sec = ss; t.tm_isdst = -1;
  return mktime(&t);
}
void puneOra(time_t t) { timeval tv = {t, 0}; settimeofday(&tv, nullptr); }
tm acum() { time_t t = time(nullptr); tm r; localtime_r(&t, &r); return r; }

// Boxele se aud? Microfonul din cutie asculta: intai liniste, apoi un ton de 1 kHz la volum maxim.
int p2pMic() {
  int mn = 4095, mx = 0;
  uint32_t urm = micros();
  for (int i = 0; i < 320; i++) { while ((int32_t)(micros() - urm) < 0) {} urm += 62; int v = analogRead(PIN_MIC); mn = min(mn, v); mx = max(mx, v); }
  return mx - mn;
}
void testBoxe(int sec) {
  sec = constrain(sec, 1, 10);
  uint32_t r1 = REG_READ(RTC_IO_PAD_DAC1_REG), r2 = REG_READ(RTC_IO_PAD_DAC2_REG);
  Serial.printf("Q DAC1 reg %08X (pornit %d, pe pin %d, valoare %u)  DAC2 reg %08X (pornit %d, pe pin %d)  timer %u\n", r1, (r1 >> 18) & 1, (r1 >> 17) & 1, (r1 >> 19) & 0xFF, r2, (r2 >> 18) & 1, (r2 >> 17) & 1, isrN);
  long s = 0; for (int k = 0; k < 20; k++) { s += p2pMic(); delay(30); }
  Serial.printf("Q liniste: microfon %ld\n", s / 20);
  float v0 = volum; volum = 1.0f;
  static uint8_t b[256];
  uint32_t t0 = millis(); long sT = 0; int nT = 0, faza = 0;
  while (millis() - t0 < (uint32_t)sec * 1000) {
    while (xStreamBufferSpacesAvailable(sbVoce) >= 256) {
      for (int i = 0; i < 256; i++) b[i] = 128 + (int)(120 * sinf(2 * PI * 1000 * (faza++) / SR));
      xStreamBufferSend(sbVoce, b, 256, 0);
    }
    voceFlush = true;
    sT += p2pMic(); nT++;
    delay(20);
  }
  delay(400);
  volum = v0;
  uint32_t r1b = REG_READ(RTC_IO_PAD_DAC1_REG);
  Serial.printf("Q cu ton: microfon %ld (DAC1 acum %u)  => %s\n", sT / max(1, nT), (r1b >> 19) & 0xFF,
                sT / max(1, nT) > s / 20 * 2 + 150 ? "SE AUDE" : "NU SE AUDE");
}

void citesteSerial() {
  static char linie[700]; static int n = 0;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      linie[n] = 0;
      if (n == 1 && linie[0] == 'P') testPerft();
      if (n == 1 && linie[0] == 'S') testViteza();
      if (n == 1 && linie[0] == 'M') diagMic = true;
      if (n > 1 && linie[0] == 'B') { int sec = atoi(linie + 1); for (int i = 0; i < sec * 4; i++) bip(440, 250); }   // "B<sec>": ton de proba pe boxe
      if (n > 1 && linie[0] == 'Q') testBoxe(atoi(linie + 1));   // "Q<sec>": ton tare + microfonul asculta (se aud boxele?)
      if (n > 1 && linie[0] == 'U') { volum = constrain(atoi(linie + 1), 0, 100) / 100.0f; Serial.printf("volum %d%%\n", (int)(volum * 100)); }   // "U<0-100>": volumul boxelor
      if (n == 1 && linie[0] == 'D') {   // "D": poza ecranului (ce e in canvas), RGB565, pentru verificare pe Mac
        Serial.print("IMG\n");
        Serial.write((uint8_t *)cv->getBuffer(), W * H * 2);
        Serial.print("\nEND\n");
      }
      if (n == 2 && linie[0] == 'K') apasaFals = linie[1] - '0';
      if (n > 1 && linie[0] == 'A') { tinutFalsPana = millis() + atoi(linie + 1); apasaFals = BA; }   // "A<ms>": A tinut atatea ms (test vorbit)
      if (n > 1 && linie[0] == 'J') { primeste(linie + 1, n - 1); }   // "J<json>": un mesaj ca de la server (test)
      if (n > 1 && linie[0] == 'V' && wsOk) {   // "V<text>": o fraza scrisa in loc de vorbita (test)
        JsonDocument d; d["t"] = "text"; d["text"] = linie + 1;
        String j; serializeJson(d, j); trimiteTXT(j.c_str());
      }
      if (n > 1 && linie[0] == 'T') {
        time_t t = strtoul(linie + 1, nullptr, 10);
        if (t > 1700000000) { puneOra(t); mem.putUInt("ora", t); Serial.println("ora setata"); }
      }
      n = 0;
    } else if (n < 699) linie[n++] = c;
  }
}

// ---------------- microfon ----------------
const int PRAG_MIC = 1500;   // varf-varf din 4095; vezi "mic" pe Serial
int nivelMic() {
  int mn = 4095, mx = 0;
  for (int i = 0; i < 80; i++) { int v = analogRead(PIN_MIC); mn = min(mn, v); mx = max(mx, v); }
  return mx - mn;
}

// ---------------- fata cu ochi ----------------
enum Mood { M_NORMAL, M_FERICIT, M_SOMNOROS, M_CURIOS, M_MIRAT };
Mood mood = M_NORMAL;
uint32_t moodPana, tClipit, tPrivire, tCadru, tMicLog;
int clipFaza = -1;
const float CLIP[] = {0.55, 0.15, 0.05, 0.15, 0.55, 1.0};
const int NCLIP = 6;
float deschis = 1;
int privX = 0, privY = 0, tintaX = 0, tintaY = 0;
int ultimMin = -1, ultimConex = -1;
bool deRedesenat = true;

void unOchi(int cx, int cy, int w, int h, bool stang) {
  if (mood == M_FERICIT) {
    // ochi ca un arc (ca .mood-happy): partea de jos acoperita cu culoarea fundalului
    uint16_t bg = bgPx(cx, cy);
    cv->fillRoundRect(cx - w / 2, cy - 12, w, 26, 11, INK);
    cv->fillRoundRect(cx - w / 2 - 3, cy + 1, w + 6, 26, 13, bg);
    cv->fillRoundRect(stang ? cx - w / 2 - 5 : cx + w / 2 - 7, cy + 12, 12, 5, 2, OBRAZ);
    return;
  }
  int hh = max(4, (int)(h * deschis));
  cv->fillRoundRect(cx - w / 2, cy - hh / 2, w, hh, min(w, hh) / 2, INK);
}

void desenOchi() {
  fundalZona(0, 12, W, 84);
  for (int i = 0; i < 2; i++) {
    bool st = i == 0;
    int w = 22, h = 40;
    if (mood == M_MIRAT) { w = 25; h = 48; }
    if (mood == M_SOMNOROS) h = 7;
    if (mood == M_CURIOS) h = st ? 32 : 44;
    int cx = 80 + (st ? -23 : 23) + privX, cy = 54 + privY;
    unOchi(cx, cy, w, h, st);
  }
  trimite(0, 12, W, 84);
}

void baraSus() {
  fundalZona(0, 0, W, 12);
  baraStatus(true);
  trimite(0, 0, W, 12);
  ultimConex = wsOk * 2 + wifiOk;
  ultimMin = acum().tm_min;
}

void hintFata() {
  fundalZona(0, 96, W, 32);
  if (wsOk) { scrieStil("ține A și vorbește", 0, 102, 26, GRI_STATUS, 1, 0, 10, 4); scrieStil("B: jocuri", 0, 114, 26, GRI_HINT, 1, 0, 10, 4); }
  else { scrieStil("A sau B: jocuri", 0, 102, 26, GRI_STATUS, 1, 0, 10, 4); scrieStil(wifiOk ? "caut serverul..." : "fără Wi-Fi", 0, 114, 26, GRI_HINT, 1, 0, 10, 4); }
  trimite(0, 96, W, 32);
}

void seteazaMood(int m, uint32_t ms) { mood = (Mood)m; moodPana = ms ? millis() + ms : 0; deRedesenat = true; }

void laFata(int m = M_NORMAL, uint32_t ms = 0) {
  stare = FATA;
  tActiv = millis();
  fundal();
  trimite(0, 0, W, H);
  baraSus();
  hintFata();
  privX = privY = tintaX = tintaY = 0;
  clipFaza = -1; deschis = 1;
  tClipit = millis() + random(1500, 4000);
  tPrivire = millis() + random(1500, 3500);
  seteazaMood(m, ms);
}

void loopFata() {
  uint32_t now = millis();
  if (apasat[BA]) { if (wsOk) vorbeste(); else laMeniu(); return; }
  if (apasat[BB]) { laMeniu(); return; }
  if (apasat[ST]) { tintaX = -11; tintaY = 0; tPrivire = now + 1500; seteazaMood(M_CURIOS, 1500); }
  if (apasat[DR]) { tintaX = 11; tintaY = 0; tPrivire = now + 1500; seteazaMood(M_CURIOS, 1500); }
  if ((apasat[SUS] || apasat[JOS]) && muzActiv && laMuzica()) { schimbaVolum(apasat[SUS] ? 10 : -10); return; }
  if (apasat[SUS] || apasat[JOS]) seteazaMood(M_FERICIT, 1600);
  if (muzActiv && !muzEcran.isNull() && now - tActiv > 5000 && laMuzica()) return;   // canta muzica: inapoi la ecranul ei

  int mic = nivelMic();
  if (mic > PRAG_MIC && mood != M_FERICIT) { seteazaMood(M_MIRAT, 900); tintaX = 0; tintaY = -5; tPrivire = now + 900; }

  uint32_t liniste = now - tActiv;
  if (liniste > 20000) { laCeas(); return; }
  if (liniste > 16500 && mood != M_SOMNOROS) seteazaMood(M_SOMNOROS, 0);
  if (moodPana && now > moodPana) { seteazaMood(M_NORMAL, 0); tintaY = 0; }

  if (now >= tClipit && clipFaza < 0 && mood != M_SOMNOROS && mood != M_FERICIT) {
    clipFaza = 0;
    tClipit = now + (random(5) == 0 ? 300 : random(2500, 6500));   // uneori clipeste de doua ori
  }
  if (now >= tPrivire && mood == M_NORMAL) {
    const int xs[] = {-9, -5, 0, 0, 0, 5, 9}, ys[] = {-4, 0, 0, 3};
    tintaX = xs[random(7)]; tintaY = ys[random(4)];
    tPrivire = now + random(2000, 5000);
  }

  if (now - tCadru < 33) return;
  tCadru = now;
  if (clipFaza >= 0) { deschis = CLIP[clipFaza++]; if (clipFaza >= NCLIP) clipFaza = -1; deRedesenat = true; }
  if (privX != tintaX) { privX += constrain(tintaX - privX, -3, 3); deRedesenat = true; }
  if (privY != tintaY) { privY += constrain(tintaY - privY, -2, 2); deRedesenat = true; }
  if (deRedesenat) { desenOchi(); deRedesenat = false; }
  if (acum().tm_min != ultimMin || ultimConex != wsOk * 2 + wifiOk) {
    bool hint = ultimConex != wsOk * 2 + wifiOk;
    baraSus();
    if (hint) hintFata();
  }
}

// ---------------- ceas ----------------
int ultimSec = -1;

void desenCeas() {
  tm t = acum();
  fundal();
  baraStatus(false);   // ora o data e destul (ca pe simulator)
  char hh[4], mm[4];
  snprintf(hh, sizeof(hh), "%d", t.tm_hour);
  snprintf(mm, sizeof(mm), "%02d", t.tm_min);
  char tot[8]; snprintf(tot, sizeof(tot), "%s:%s", hh, mm);
  cv->setFont(&FreeSansBold24pt7b); cv->setTextSize(1);
  int16_t x1, y1; uint16_t w, h;
  cv->getTextBounds(tot, 0, 0, &x1, &y1, &w, &h);
  cv->setCursor((W - w) / 2 - x1, 64);
  cv->setTextColor(INK); cv->print(hh);
  cv->setTextColor(t.tm_sec % 2 ? INEL : INK); cv->print(":");
  cv->setTextColor(INK); cv->print(mm);
  cv->setFont();
  const char *ZI[] = {"duminică", "luni", "marți", "miercuri", "joi", "vineri", "sâmbătă"};
  char data[40]; snprintf(data, sizeof(data), "%s, %d %s", ZI[t.tm_wday], t.tm_mday, LUNI[t.tm_mon]);
  if (scrieMare(data, 4, 0, 152, 0, 9, true, 16) == 1) scrieMare(data, 4, 70, 152, GRI_DATA, 1, true, 16);
  else scrieStil(data, 0, 76, 26, GRI_DATA, 1, 0, 10, 1 | 4);
  if (urmAlarma.length()) {
    decodeaza(urmAlarma.c_str(), false);
    int lat = nGl * 7 + 14, x = (W - lat) / 2;
    clopotel(x + 5, 108, 4);
    scrieStil(urmAlarma.c_str(), x + 14, 104, 20, AMBER, 1, 0, 10, 1);
  }
  trimite(0, 0, W, H);
}

void laCeas() { stare = CEAS; ultimSec = -1; }

void loopCeas() {
  if (apasat[BA] && wsOk) { vorbeste(); return; }
  for (int i = 0; i < NB; i++) if (apasat[i]) { laFata(M_FERICIT, 1300); return; }
  int mic = nivelMic();
  if (mic > PRAG_MIC * 3 / 2) { laFata(M_MIRAT, 1200); return; }
  tm t = acum();
  if (t.tm_sec != ultimSec) { ultimSec = t.tm_sec; desenCeas(); }
}

// ---------------- meniu ----------------
int alegere = 0;
const char *OPTIUNI[] = {"Șah cu Lerna", "Flappy cu vocea", "Quiz rapid", "Snake", "Test de reacție"};
const uint16_t CUL_OPT[] = {CREM, LERNA, MOV, VERDE, GALBEN};
const int NOPT = 5;

void desenMeniu() {
  fundal();
  baraStatus(true);
  scrieStil("jocuri", 8, 15, 20, AMBER, 1, 0, 10, 1 | 2);
  for (int i = 0; i < NOPT; i++) {
    int y = 28 + i * 17;
    bool sel = i == alegere;
    if (sel) cv->fillRoundRect(6, y, 148, 15, 4, AMBER);
    scrieStil(OPTIUNI[i], 14, y + 4, 19, sel ? PE_PORT : INK, 1, 0, 10, sel ? 1 : 0);
  }
  scrieStil("A: start   B: înapoi", 0, 117, 26, GRI_STATUS, 1, 0, 10, 4);
  trimite(0, 0, W, H);
}

void laMeniu() { stare = MENIU; tActiv = millis(); desenMeniu(); }

void loopMeniu() {
  if (apasat[BB]) { laFata(); return; }
  if (millis() - tActiv > 45000) { laFata(); return; }
  if (apasat[SUS]) { alegere = (alegere + NOPT - 1) % NOPT; desenMeniu(); }
  if (apasat[JOS]) { alegere = (alegere + 1) % NOPT; desenMeniu(); }
  if (apasat[BA]) {
    if (alegere == 0) incepeSah();
    else if (alegere == 1) incepeFlappy();
    else if (alegere == 2) incepeQuiz();
    else if (alegere == 3) incepeSnake();
    else incepeReactie();
  }
}

// ---------------- pornire ----------------
void ecranPornire(const char *sub) {
  fundal();
  cv->setFont(&FreeSansBold24pt7b); cv->setTextSize(1); cv->setTextColor(AMBER);
  int16_t x1, y1; uint16_t w, h;
  cv->getTextBounds("lerna", 0, 0, &x1, &y1, &w, &h);
  cv->setCursor((W - w) / 2 - x1, 66); cv->print("lerna");
  cv->setFont();
  scrieStil(sub, 0, 86, 26, GRI_STATUS, 1, 0, 10, 4);
  trimite(0, 0, W, H);
}

void setup() {
  Serial.begin(115200);
  Serial.printf("motiv pornire: %d (1 curent, 3 software, 4 eroare, 5-7 paznic, 9 tensiune scazuta)\n", (int)esp_reset_reason());
  for (int i = 0; i < NB; i++) pinMode(PINI[i], INPUT_PULLUP);
  delay(20);
  for (int i = 0; i < NB; i++) tinut[i] = digitalRead(PINI[i]) == LOW;   // un buton blocat apasat nu conteaza
  pinMode(PIN_BL, OUTPUT); digitalWrite(PIN_BL, HIGH);
  analogReadResolution(12);
  SPI.begin(PIN_SCK, -1, PIN_SDA, -1);   // fara MISO: D19 ramane pentru butonul "dreapta"
  tft.setSPISpeed(8000000);
  tft.initR(INITR_BLACKTAB);
  tft.setRotation(1);
  { uint8_t m = ST77XX_MADCTL_MY | ST77XX_MADCTL_MV | ST7735_MADCTL_BGR; tft.sendCommand(ST77XX_MADCTL, &m, 1); }   // panoul e BGR
  cv = new GFXcanvas16(W, H);
  cv->setTextWrap(false);   // textul care nu incape se taie, nu sare pe randul urmator
  initFundal();
  mem.begin("lerna", false);
  randomSeed(esp_random());

  setenv("TZ", "EET-2EEST,M3.5.0/3,M10.5.0/4", 1);   // ora Romaniei, cu vara/iarna
  tzset();
  time_t t = max((time_t)oraCompilare(), (time_t)mem.getUInt("ora", 0));
  puneOra(t);
  tSalvat = millis();

  ecranPornire("pornesc...");
  delay(700);
  ecranPornire("caut Wi-Fi...");
  pornesteSunet();
  pornesteWifi();
  laFata(M_FERICIT, 1500);
  Serial.println("Lerna pornit");
}

// "M": la fiecare 50 ms scrie varf-varf, RMS si media microfonului (cam 20 ms de sunet la ~16 kHz)
void scrieMic() {
  static uint32_t t;
  if (millis() - t < 50) return;
  t = millis();
  static int16_t b[320];
  uint32_t t0 = micros(), urm = t0;
  long sum = 0;
  for (int i = 0; i < 320; i++) { while ((int32_t)(micros() - urm) < 0) {} urm += 62; b[i] = analogRead(PIN_MIC); sum += b[i]; }
  uint32_t dur = micros() - t0;
  int med = sum / 320, mn = 4095, mx = 0; double sq = 0;
  for (int i = 0; i < 320; i++) { mn = min(mn, (int)b[i]); mx = max(mx, (int)b[i]); sq += (double)(b[i] - med) * (b[i] - med); }
  Serial.printf("M %lu p2p %d rms %d med %d us %lu\n", (unsigned long)millis(), mx - mn, (int)sqrt(sq / 320), med, (unsigned long)dur);
}

void loop() {
  citesteSerial();
  if (diagMic) scrieMic();
  citesteButoane();
  uint32_t t0 = millis();
  voceLoop();   // doar ce a venit de la server; reteaua are firul ei (taskRetea)
  uint32_t t2 = millis();
  if (t2 - t0 > 500) Serial.printf("LENT voceLoop %u ms\n", t2 - t0);
  if (millis() - tSalvat > 300000) { tSalvat = millis(); mem.putUInt("ora", (uint32_t)time(nullptr)); }
  switch (stare) {
    case FATA: loopFata(); break;
    case CEAS: loopCeas(); break;
    case MENIU: loopMeniu(); break;
    case QUIZ: loopQuiz(); break;
    case SNAKE: loopSnake(); break;
    case REACTIE: loopReactie(); break;
    case SAH: loopSah(); break;
    case FLAPPY: loopFlappy(); break;
    case SERVER: loopServer(); break;
  }
  if (millis() - t2 > 500) Serial.printf("LENT ecran (stare %d) %u ms\n", stare, millis() - t2);
  delay(2);
}
