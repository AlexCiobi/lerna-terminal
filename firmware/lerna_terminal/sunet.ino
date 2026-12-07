// Boxele: DAC D25 + D26 -> PAM8610. Vocea vine binar pe WebSocket (8 biti mono 16 kHz: hello cere "u8_16k",
// de 3 ori mai putin Wi-Fi decat PCM16 24 kHz), muzica prin HTTP de la server (/api/music/pcm: 8 biti mono 16 kHz).
// Un task pe nucleul 1 amesteca vocea peste muzica (muzica scade cand vorbeste) intr-un inel; un timer (16 kHz)
// scoate cate un esantion pe DAC. Nu folosim DAC-ul cu DMA (dac_continuous): pe ESP32 ii strica Wi-Fi-ul (scanarea gasea 0 retele).
#include "freertos/stream_buffer.h"
#include "soc/rtc_io_reg.h"
#include "soc/sens_reg.h"

const int SR = 16000, BLOC = 256;     // timer la 62,5 us (2 MHz / 125); pe boxele mici 16 kHz nu se aude diferit de 24
const int INEL_DAC = 2048;                // puterea lui 2 (128 ms la 16 kHz)
DRAM_ATTR uint8_t inelDac[INEL_DAC];
volatile uint32_t inelScris = 0, inelCitit = 0;
hw_timer_t *timerSunet = nullptr;
StreamBufferHandle_t sbVoce, sbMuz;
volatile bool voceFlush = false, muzDuck = false;
volatile bool voceGoleste = false, muzGoleste = false;   // le goleste cititorul (taskSunet): un stream buffer nu se reseteaza de pe alt fir
volatile int muzCerere = 0;           // 1 porneste muzUrl, 2 opreste: cerute de firul ecranului, facute de firul de retea
char muzUrl[700];
SemaphoreHandle_t mtxMuz;
volatile float volum = 1.0f;          // 0..1
String serverIP;                      // il afla voceLoop (mDNS); muzica il foloseste pentru HTTP
WiFiClient muz;
bool muzActiv = false, muzPauza = false, muzAntet = false, muzAnuntat = false;
int muzCrlf = 0;
uint32_t muzOcteti = 0;
int voceRest = -1;                    // un octet ramas dintr-un cadru impar
JsonDocument muzEcran;                // ultimul ecran "music" de la server: ramane pe ecran cat canta piesa
volatile int muzNivel = 0;           // 0..127, cat de tare e muzica in ultimii ~10 ms
volatile uint32_t muzCantat = 0;      // esantioane de muzica trecute spre boxe la piesa curenta

volatile uint32_t isrN = 0;
void IRAM_ATTR laEsantion() {
  isrN++;
  uint8_t x = 128;
  if (inelCitit != inelScris) { x = inelDac[inelCitit & (INEL_DAC - 1)]; inelCitit++; }
  SET_PERI_REG_BITS(RTC_IO_PAD_DAC1_REG, RTC_IO_PDAC1_DAC, x, RTC_IO_PDAC1_DAC_S);
  SET_PERI_REG_BITS(RTC_IO_PAD_DAC2_REG, RTC_IO_PDAC2_DAC, x, RTC_IO_PDAC2_DAC_S);
}

void taskSunet(void *) {
  timerSunet = timerBegin(2000000);            // pornit aici, ca intreruperea sa stea pe nucleul 1: pe 0 sufoca Wi-Fi-ul (pachete pierdute cat canta muzica)
  timerAttachInterrupt(timerSunet, &laEsantion);
  timerAlarm(timerSunet, 125, true, 0);
  static uint8_t v[BLOC], m[BLOC];
  for (;;) {
    if (voceGoleste) { while (xStreamBufferReceive(sbVoce, v, BLOC, 0)) {} voceFlush = false; voceGoleste = false; }
    if (muzGoleste) { while (xStreamBufferReceive(sbMuz, m, BLOC, 0)) {} muzGoleste = false; }
    if (INEL_DAC - (inelScris - inelCitit) < BLOC) { vTaskDelay(1); continue; }
    size_t nv = 0, nm = 0;
    size_t av = xStreamBufferBytesAvailable(sbVoce);
    if (av >= BLOC || (voceFlush && av)) nv = xStreamBufferReceive(sbVoce, v, BLOC, 0);
    else if (voceFlush) voceFlush = false;
    if (xStreamBufferBytesAvailable(sbMuz) >= BLOC) nm = xStreamBufferReceive(sbMuz, m, BLOC, 0);
    if (nm) {   // cat de tare e muzica acum (barele de pe ecranul de muzica) si cat s-a cantat
      int s = 0;
      for (int i = 0; i < (int)nm; i += 4) s += abs((int)m[i] - 128);
      muzNivel = s * 4 / (int)nm;
      muzCantat += nm;
    }
    if (!nv && !nm) { vTaskDelay(1); continue; }   // liniste: timerul tine DAC-ul la mijloc
    float gm = (nv || muzDuck) ? 0.25f : 0.8f;
    float g = volum;
    int n = max(nv, nm);
    for (int i = 0; i < n; i++) {
      float s = 0;
      if (i < (int)nv) s += (v[i] - 128);
      if (i < (int)nm) s += (m[i] - 128) * gm;
      int x = 128 + (int)(s * g);
      inelDac[(inelScris + i) & (INEL_DAC - 1)] = x < 0 ? 0 : x > 255 ? 255 : x;
    }
    inelScris += n;
  }
}

void pornesteSunet() {
  sbVoce = xStreamBufferCreate(6 * 1024, 1);   // 0,375 s la 16 kHz; serverul trimite vocea cel mult 0,2 s inainte
  sbMuz = xStreamBufferCreate(7 * 1024, 1);    // 0,45 s; serverul trimite cel mult 0,3 s inainte, ca nimic sa nu astepte necitit in Wi-Fi
  mtxMuz = xSemaphoreCreateMutex();
  if (!sbVoce || !sbMuz) { Serial.println("sunet: nu am memorie pentru boxe"); sbVoce = sbMuz = nullptr; return; }
  dacWrite(25, 128); dacWrite(26, 128);        // porneste DAC-urile pe pini; apoi scriem direct in registri
  // DAC-ul iese pe pin doar daca pinul e dat partii analogice (MUX_SEL=1). Dupa dacWrite registrul arata MUX_SEL=0:
  // DAC-ul calcula sunetul, dar nu ajungea pe D25/D26, deci boxele taceau. Il legam explicit.
  for (gpio_num_t g : {GPIO_NUM_25, GPIO_NUM_26}) {
    rtc_gpio_init(g);
    rtc_gpio_set_direction(g, RTC_GPIO_MODE_DISABLED);
    rtc_gpio_pullup_dis(g);
    rtc_gpio_pulldown_dis(g);
  }
  SET_PERI_REG_MASK(RTC_IO_PAD_DAC1_REG, RTC_IO_PDAC1_XPD_DAC | RTC_IO_PDAC1_DAC_XPD_FORCE);
  SET_PERI_REG_MASK(RTC_IO_PAD_DAC2_REG, RTC_IO_PDAC2_XPD_DAC | RTC_IO_PDAC2_DAC_XPD_FORCE);
  CLEAR_PERI_REG_MASK(SENS_SAR_DAC_CTRL1_REG, SENS_SW_TONE_EN);                       // fara generatorul de ton intern
  CLEAR_PERI_REG_MASK(SENS_SAR_DAC_CTRL2_REG, SENS_DAC_CW_EN1_M | SENS_DAC_CW_EN2_M);   // iesirea vine din registrul nostru
  volum = mem.getUChar("volum", 80) / 100.0f;   // volumul ales cu SUS/JOS ramane si dupa repornire
  xTaskCreatePinnedToCore(taskSunet, "sunet", 3072, nullptr, 4, nullptr, 1);
  bip(880, 120); bip(1320, 160);   // la pornire: se aude = boxele, PAM-ul si firele merg
  delay(300);
  Serial.printf("boxe pornite (timer %u, scris %u, citit %u, timer=%p)\n", isrN, inelScris, inelCitit, timerSunet);
}

// un ton scurt, prin coada vocii
void bip(int frecv, int ms) {
  if (!sbVoce) return;
  static uint8_t b[BLOC];
  int n = SR * ms / 1000, faza = 0;
  for (int k = 0; k < n; k += BLOC) {
    int c = min(BLOC, n - k);
    for (int i = 0; i < c; i++) { b[i] = 128 + (int)(70 * sinf(2 * PI * frecv * (faza++) / SR)); }
    xStreamBufferSend(sbVoce, b, c, pdMS_TO_TICKS(500));
  }
  voceFlush = true;
}

// ---------------- vocea (de la WebSocket) ----------------
void voceIncepe() { voceRest = -1; }
void voceGata() { voceFlush = true; }
void voceOpreste() { if (sbVoce) voceGoleste = true; voceRest = -1; }

// pe firul de retea: vocea vine deja ca 8 biti fara semn, 16 kHz
void voceDate(const uint8_t *p, size_t len) {
  if (!sbVoce) return;
  xStreamBufferSend(sbVoce, p, len, 0);   // fara asteptare; serverul trimite in ritmul vorbirii
}

// ---------------- muzica (HTTP de la server) ----------------
String muzStareAmanata;   // "ended"/"error" cat timp serverul era deconectat: trimis la reconectare, ca muzica sa mearga mai departe
void muzicaStare(const char *st) {
  String j = String("{\"t\":\"music_state\",\"state\":\"") + st + "\"}";
  if (!wsOk) { if (strcmp(st, "playing")) muzStareAmanata = j; return; }
  uint32_t t = millis();
  ws.sendTXT(j);
  if (millis() - t > 300) Serial.printf("LENT trimis music_state %s: %u ms\n", st, millis() - t);
}

String codeazaUrl(const char *s) {
  String o; const char *h = "0123456789ABCDEF";
  for (; *s; s++) {
    char c = *s;
    if (isalnum((unsigned char)c) || strchr("-_.~/", c)) o += c;
    else { o += '%'; o += h[(uint8_t)c >> 4]; o += h[c & 15]; }
  }
  return o;
}

// pe firul de retea
void muzicaOpreste() {
  if (muz.connected()) muz.stop();
  muzActiv = false; muzPauza = false;
  if (sbMuz) muzGoleste = true;
}

void muzicaPorneste(const char *url) {
  muzicaOpreste();
  if (!url || !*url || !serverIP.length()) { muzicaStare("error"); return; }
  uint32_t tc = millis();
  bool con = muz.connect(serverIP.c_str(), SERVER_PORT, 3000);
  if (millis() - tc > 300) Serial.printf("LENT muzica connect %u ms\n", millis() - tc);
  if (!con) { Serial.println("muzica: serverul nu raspunde"); muzicaStare("error"); return; }
  muz.printf("GET /api/music/pcm?rate=%d&u=%s HTTP/1.0\r\nHost: %s\r\n\r\n", SR, codeazaUrl(url).c_str(), serverIP.c_str());
  muzActiv = true; muzAntet = true; muzCrlf = 0; muzOcteti = 0; muzAnuntat = false; muzCantat = 0; muzNivel = 0;
  Serial.printf("muzica: %s\n", url);
}

uint32_t tUltimOct, octPrec;   // ultima data cand a venit muzica (pentru muzica inghetata)

// pe firul ecranului: doar cere; pornirea/oprirea (WiFiClient) le face firul de retea
void muzica(JsonDocument &d) {
  const char *a = d["action"] | "";
  if (!strcmp(a, "play")) {
    xSemaphoreTake(mtxMuz, portMAX_DELAY);
    strlcpy(muzUrl, d["url"] | "", sizeof(muzUrl));
    muzCerere = 1;
    xSemaphoreGive(mtxMuz);
  }
  else if (!strcmp(a, "pause")) muzPauza = true;
  else if (!strcmp(a, "resume")) muzPauza = false;
  else if (!strcmp(a, "stop")) { muzCerere = 2; muzActiv = false; muzEcran.clear(); }
  else if (!strcmp(a, "duck")) muzDuck = true;
  else if (!strcmp(a, "unduck")) muzDuck = false;
}

// pe firul de retea
void sunetLoop() {
  if (muzCerere && mtxMuz) {
    static char u[700];
    xSemaphoreTake(mtxMuz, portMAX_DELAY);
    int c = muzCerere; muzCerere = 0;
    strlcpy(u, muzUrl, sizeof(u));
    xSemaphoreGive(mtxMuz);
    if (c == 1) muzicaPorneste(u); else muzicaOpreste();
  }
  if (!sbMuz || !muzActiv || muzPauza) { tUltimOct = millis(); return; }
  static uint8_t b[1024];
  while (muzAntet && muz.available()) {   // sarim antetul HTTP pana la linia goala
    int c = muz.read();
    if (c == '\n') { if (++muzCrlf == 2) muzAntet = false; }
    else if (c != '\r') muzCrlf = 0;
  }
  for (int pas = 0; pas < 4 && !muzAntet; pas++) {
    int av = muz.available();
    if (av <= 0) break;
    size_t loc = xStreamBufferSpacesAvailable(sbMuz);
    if (loc < 256) break;
    int n = muz.read(b, min((size_t)av, min(loc, sizeof(b))));
    if (n <= 0) break;
    xStreamBufferSend(sbMuz, b, n, 0);
    muzOcteti += n;
    if (!muzAnuntat && muzOcteti > SR) { muzAnuntat = true; muzicaStare("playing"); }
  }
  // muzica inghetata (conexiunea a ramas deschisa, dar nu mai vine nimic): o cerem din nou
  if (muzOcteti != octPrec) { octPrec = muzOcteti; tUltimOct = millis(); }
  if (muzOcteti > 0 && millis() - tUltimOct > 8000) {
    Serial.printf("muzica: nu mai vine nimic de 8 s (la %u s), trec la urmatoarea\n", muzOcteti / SR);
    muzicaOpreste();
    muzicaStare("ended");
    return;
  }
  if (!muz.connected() && !muz.available()) {
    muzActiv = false;
    Serial.printf("muzica: gata (%u s)\n", muzOcteti / SR);
    muzicaStare(muzOcteti > SR ? "ended" : "error");
  }
}

String stareSunet() {
  char b[120];
  snprintf(b, sizeof(b), "timer %u inel %u voce %u muz %u muzOct %u", isrN, inelScris - inelCitit,
           sbVoce ? xStreamBufferBytesAvailable(sbVoce) : 0, sbMuz ? xStreamBufferBytesAvailable(sbMuz) : 0, muzOcteti);
  return String(b);
}
