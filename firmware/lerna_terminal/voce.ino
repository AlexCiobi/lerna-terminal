// Lerna cu serverul: Wi-Fi, WebSocket dupa docs/PROTOCOL.md, vorbitul tinand A, ecranele serverului pe 160x128.
// Vocea si muzica ies pe boxe (sunet.ino); textul fiecarei propozitii sta pe ecran cat dureaza vocea
// (secundele vin in audio_end), dar cel putin cat sa apuci sa-l citesti.

WebSocketsClient ws;
bool wsOk = false, wifiOk = false;
const char *wifiNume = "";
// toate antenele cu un nume cunoscut (repetorul si routerul au acelasi nume); trecem la urmatoarea dupa 4 refuzuri
struct { uint8_t bssid[6]; int canal; int k; } antene[6];
int nAntene = 0, antenaCrt = 0;
volatile int refuzuri = 0;

uint32_t tLegare;

void legaAntena(int a) {
  antenaCrt = a % nAntene; refuzuri = 0; tLegare = millis();
  int k = antene[antenaCrt].k;
  wifiNume = WIFI_RETELE[k][0];
  const uint8_t *b = antene[antenaCrt].bssid;
  Serial.printf("ma conectez la %s, antena %02X:%02X:%02X:%02X:%02X:%02X canal %d\n", wifiNume, b[0], b[1], b[2], b[3], b[4], b[5], antene[antenaCrt].canal);
  WiFi.disconnect();
  WiFi.begin(WIFI_RETELE[k][0], WIFI_RETELE[k][1], antene[antenaCrt].canal, antene[antenaCrt].bssid);
}

// ---------------- coada de propozitii si ecrane ----------------
// Ca pe simulator: un ecran "cu voce" apare cand incepe propozitia lui (audio_begin), un ecran simplu
// apare dupa ce s-a terminat vocea de dinainte. Durata propozitiei vine in audio_end.
const int NSEG = 48;
Seg coada[NSEG];
int cN = 0;
String pend[8];
int nPend = 0, lungProp = 0;
bool canta = false;   // o propozitie "se aude" acum (pe ecran)
uint32_t segStart, tPend, tUltimSeg, tSubFin, tFlash, tThink;
JsonDocument ecran;          // ecranul curent primit de la server
String subtitlu, auzit, urmAlarma;
bool suna = false, deRedServer = false, scrollManual = false;
// Oglinda (demo): Chrome de pe laptop e microfonul si boxele; ne spune ce sa aratam exact cand arata si el,
// deci nu mai numaram noi cat dureaza vocea. Unda vine din nivelul microfonului laptopului ("lvl").
bool oglinda = false, undaNoua = false;
uint32_t tOglMuz = 0;
int scrollCard = 0, randuriCard = 0;

void pune(int tip, const String &j, int32_t dur, int lung) {
  if (cN == NSEG) { for (int i = 1; i < NSEG; i++) coada[i - 1] = coada[i]; cN--; }
  Seg &s = coada[cN++];
  s.tip = tip; s.json = j; s.dur = dur; s.lung = lung;
}
void scoate(int k) { for (int i = k + 1; i < cN; i++) coada[i - 1] = coada[i]; cN--; }

void golesteCoada() { cN = 0; nPend = 0; canta = false; if (subtitlu.length()) tSubFin = millis(); }

void aplicaPend() {
  lungProp = 0;
  for (int i = 0; i < nPend; i++) {
    JsonDocument d;
    if (!deserializeJson(d, pend[i])) {
      const char *t = d["text"] | "";
      lungProp += strcmp(d["view"] | "", "card") ? strlen(t) : 60;
    }
    aplica(pend[i]);
  }
  nPend = 0;
}

void trimiteBtn(const char *id) {
  if (!wsOk) return;
  char s[64]; snprintf(s, sizeof(s), "{\"t\":\"btn\",\"id\":\"%s\",\"action\":\"press\"}", id);
  trimiteTXT(s);
}

int moodDin(const char *m) {
  if (!strcmp(m, "happy") || !strcmp(m, "proud")) return M_FERICIT;
  if (!strcmp(m, "curious")) return M_CURIOS;
  if (!strcmp(m, "sleepy")) return M_SOMNOROS;
  return M_NORMAL;
}

bool inJoc() { return stare == MENIU || stare == QUIZ || stare == SNAKE || stare == REACTIE || stare == SAH || stare == FLAPPY; }

// un mesaj din coada ajunge pe ecran
void aplica(const String &j) {
  JsonDocument d;
  if (deserializeJson(d, j)) return;
  const char *t = d["t"] | "";
  if (!strcmp(t, "subtitle")) {
    subtitlu = d["text"] | "";
    tSubFin = 0;
    deRedServer = true;
    return;
  }
  const char *v = d["view"] | "face";
  if (!strcmp(v, "music")) muzEcran = d;
  Serial.printf("ecran: %s %s\n", v, (const char *)(d["text"] | d["title"] | d["mood"] | ""));
  bool alarma = !strcmp(v, "alarm") || !strcmp(d["kind"] | "", "reminder");
  if (inJoc() && !alarma) { if (strcmp(v, "face")) ecran = d; return; }   // nu stric jocul; alarma il opreste
  tActiv = millis();
  if (!strcmp(v, "face")) {
    subtitlu = "";
    if (laMuzica()) return;   // canta muzica: ramane ecranul ei, nu fata
    if (stare == CEAS) return;
    if (stare == FATA) seteazaMood(moodDin(d["mood"] | "happy"), 2500);
    else laFata(moodDin(d["mood"] | "happy"), 2500);
    return;
  }
  if (strcmp(v, "card") || strcmp(ecran["view"] | "", "card") || strcmp(ecran["title"] | "", d["title"] | "")) {
    scrollCard = 0; scrollManual = false;
  }
  if (!strcmp(v, "talk") || !strcmp(v, "card")) subtitlu = "";
  if (!strcmp(v, "think")) tThink = millis();
  if (!strcmp(v, "listen")) undaNoua = true;
  if (!strcmp(v, "talk")) tUltimSeg = millis();
  ecran = d;
  stare = SERVER;
  deRedServer = true;
}

void voceCoada() {
  for (int pas = 0; pas < 60; pas++) {
    if (canta) {
      int k = -1;
      for (int i = 0; i < cN; i++) if (coada[i].tip == 3) { k = i; break; }
      if (k < 0) { if (millis() - segStart < 20000) return; canta = false; continue; }
      uint32_t dur = constrain(max((int32_t)(coada[k].dur * 11 / 10), (int32_t)lungProp * 55), 1500, 12000);
      if (millis() - segStart < dur) return;
      scoate(k);
      canta = false;
      tUltimSeg = millis();
      if (subtitlu.length()) tSubFin = millis() + 1000;
      continue;
    }
    if (!cN) { if (nPend && millis() - tPend > 1500) aplicaPend(); return; }
    Seg s = coada[0];
    scoate(0);
    if (s.tip == 0) aplica(s.json);
    else if (s.tip == 1) { if (!nPend) tPend = millis(); if (nPend < 8) pend[nPend++] = s.json; }
    else if (s.tip == 2) { aplicaPend(); canta = true; segStart = millis(); }
  }
}

void desenUnda(bool reset);   // mai jos (are argument implicit, prototipul automat nu-l vede)
void nivelUnda(int nivel);

// ---------------- mesajele de la server ----------------
void primeste(const char *p, size_t len) {
  JsonDocument d;
  if (deserializeJson(d, p, len)) return;
  const char *t = d["t"] | "";
  if (!strcmp(t, "screen")) {
    pune((d["with_voice"] | false) ? 1 : 0, String(p, len), 0, 0);
  } else if (!strcmp(t, "subtitle")) {
    pune(1, String(p, len), 0, 0);
  } else if (!strcmp(t, "audio_begin")) {
    voceIncepe();
    pune(2, "", 0, 0);
  } else if (!strcmp(t, "audio_end")) {
    voceGata();
    pune(3, "", (int32_t)((d["seconds"] | 0.0f) * 1000), 0);
  } else if (!strcmp(t, "audio_stop")) {
    voceOpreste();
    golesteCoada();
    deRedServer = true;
  } else if (!strcmp(t, "mirror")) {
    oglinda = d["on"] | false;
    Serial.printf("oglinda %s\n", oglinda ? "pornita" : "oprita");
    if (oglinda) { golesteCoada(); voceOpreste(); }
  } else if (!strcmp(t, "lvl")) {
    if (stare == SERVER && !strcmp(ecran["view"] | "", "listen")) {
      nivelUnda(d["v"] | 0);
      static uint32_t tU;
      if (undaNoua) { undaNoua = false; desenUnda(true); tU = millis(); }
      else if (millis() - tU >= 33) { tU = millis(); desenUnda(false); }
    }
  } else if (!strcmp(t, "mpos")) {
    muzCantat = (uint32_t)(d["sec"] | 0) * SR;
    muzPauza = d["paused"] | false;
    tOglMuz = millis();
  } else if (!strcmp(t, "heard")) {
    auzit = d["text"] | "";
    deRedServer = true;
  } else if (!strcmp(t, "alarm")) {
    suna = !strcmp(d["action"] | "", "start");
    deRedServer = true;
  } else if (!strcmp(t, "status")) {
    urmAlarma = d["next_alarm"] | "";
  } else if (!strcmp(t, "music")) {
    muzica(d);
  } else if (!strcmp(t, "sound")) {
    tFlash = millis() + 350;
    deRedServer = true;
  }
}

// ---------------- firul de retea ----------------
// Tot ce tine de Wi-Fi, WebSocket si muzica (HTTP) ruleaza in taskRetea, pe nucleul 0. Biblioteca WebSocket
// si WiFiClient pot sta blocate secunde intregi cand Wi-Fi-ul sughite; inainte stateau pe firul ecranului si
// inghetau tot (ecran, butoane, sunet). Acum ecranul (nucleul 1) vorbeste cu reteaua doar prin cozi:
//   qIn: mesajele text de la server (copiate), le aplica voceLoop pe firul ecranului
//   qOut: ce trimitem (text, blocuri de microfon, sfarsitul vorbitului), le trimite firul de retea
struct Intrare { char *p; size_t len; };
struct Iesire { int8_t tip; int8_t idx; char *txt; };   // tip 0 text, 1 bloc de microfon, 2 "ptt up"
QueueHandle_t qIn, qOut;
const int NBL = 8;
int16_t inel[NBL][320];         // blocurile microfonului (20 ms fiecare)
volatile int blocInZbor = 0;   // blocuri date firului de retea si inca netrimise (nu le suprascriem)
SemaphoreHandle_t gataTrimis;

void trimiteTXT(const char *s) {
  if (!qOut) return;
  Iesire e = {0, 0, strdup(s)};
  if (!e.txt || xQueueSend(qOut, &e, 0) != pdTRUE) { free(e.txt); Serial.println("coada de trimis plina"); }
}

bool jurnalWs = false;
uint32_t golMax = 0;   // ce vine de la server, pe Serial (diagnostic)
void wsEvent(WStype_t type, uint8_t *p, size_t len) {
  if (type == WStype_CONNECTED) {
    wsOk = true;
    Serial.println("server conectat");
    ws.sendTXT("{\"t\":\"hello\",\"device\":\"esp32\",\"fw\":\"lerna-terminal-2\",\"screen\":[160,128],\"audio\":\"u8_16k\"}");
    if (muzStareAmanata.length()) { ws.sendTXT(muzStareAmanata); muzStareAmanata = ""; }
  } else if (type == WStype_DISCONNECTED) {
    oglinda = false;   // serverul ne spune iar dupa reconectare
    if (wsOk) Serial.printf("server deconectat (mem %u, rssi %d, gol max %u ms, %u octeti: %.*s)\n", ESP.getFreeHeap(), WiFi.RSSI(), golMax, len, (int)min(len, (size_t)60), (const char *)p);
    wsOk = false;
  } else if (type == WStype_TEXT) {
    if (jurnalWs) Serial.printf("ws< %.*s\n", (int)min(len, (size_t)90), (const char *)p);
    Intrare in = {(char *)malloc(len + 1), len};
    if (!in.p) return;
    memcpy(in.p, p, len); in.p[len] = 0;
    if (xQueueSend(qIn, &in, 0) != pdTRUE) { free(in.p); Serial.println("coada de primit plina"); }
  } else if (type == WStype_BIN) {
    static uint32_t nBin, tBin;
    nBin += len;
    if (jurnalWs && millis() - tBin > 1000) { tBin = millis(); Serial.printf("ws< voce %u octeti in total\n", nBin); }
    voceDate(p, len);
  } else if (jurnalWs) Serial.printf("ws eveniment %d (%u octeti)\n", type, len);
}

// ---------------- Wi-Fi ----------------
uint32_t tScan = 0;

// cauta retelele cunoscute; daca nu e niciuna, voceLoop reincearca la 20 s (hotspotul porneste mai tarziu)
bool scanPornit = false;
void alegeDinScanare(int n);

// prima scanare (la pornire) asteapta; urmatoarele merg in fundal, ca butoanele sa nu mai aiba intarziere
void scaneazaWifi(bool fundal = false) {
  if (!nAntene) { WiFi.disconnect(); delay(50); }   // nu scanam peste o incercare de conectare (abort pe nucleul 0)
  tScan = millis();
  if (fundal) { WiFi.scanNetworks(true); scanPornit = true; return; }
  alegeDinScanare(WiFi.scanNetworks());
}

void alegeDinScanare(int n) {
  Serial.printf("retele vazute: %d (memorie libera %u, bloc %u)\n", n, ESP.getFreeHeap(), ESP.getMaxAllocHeap());
  for (int i = 0; i < n; i++) Serial.printf("  %s (%d dBm, canal %d, securitate %d, %s)\n", WiFi.SSID(i).c_str(), WiFi.RSSI(i), WiFi.channel(i), WiFi.encryptionType(i), WiFi.BSSIDstr(i).c_str());
  int nr = sizeof(WIFI_RETELE) / sizeof(WIFI_RETELE[0]);
  nAntene = 0;
  for (int k = 0; k < nr; k++)
    for (int i = 0; i < n && nAntene < 6; i++)   // scanarea e sortata dupa semnal
      if (WiFi.SSID(i) == WIFI_RETELE[k][0] && !WiFi.BSSIDstr(i).startsWith("C8:3A:35")) {   // repetorul de acasa da IP, dar nu lasa pana la Mac
        memcpy(antene[nAntene].bssid, WiFi.BSSID(i), 6);
        antene[nAntene].canal = WiFi.channel(i); antene[nAntene].k = k; nAntene++;
      }
  WiFi.scanDelete();
  // intai antena prin care a mers data trecuta (repetorul da IP, dar nu lasa pana la Mac)
  uint8_t buna[6];
  int prima = 0;
  if (mem.getBytes("antena", buna, 6) == 6)
    for (int a = 0; a < nAntene; a++) if (!memcmp(antene[a].bssid, buna, 6)) prima = a;
  if (nAntene && antene[0].k == 0) prima = 0;   // hotspotul de pe iPhone (primul din secrets.h) are mereu prioritate: e reteaua de la concurs
  if (nAntene) legaAntena(prima);
  else {
    // scanarea poate rata hotspotul (semnal slab, iPhone ascuns): incercam direct dupa nume, pe rand
    static int k = 0;
    int nr = sizeof(WIFI_RETELE) / sizeof(WIFI_RETELE[0]);
    wifiNume = WIFI_RETELE[k % nr][0];
    Serial.printf("nicio retea cunoscuta in scanare, incerc direct %s\n", wifiNume);
    WiFi.disconnect();
    WiFi.begin(WIFI_RETELE[k % nr][0], WIFI_RETELE[k % nr][1]);
    k++;
  }
}

void pornesteWifi() {
  pregatesteVorbit();
  WiFi.onEvent([](WiFiEvent_t e, WiFiEventInfo_t info) {
    if (e == ARDUINO_EVENT_WIFI_STA_DISCONNECTED) { refuzuri++; Serial.printf("Wi-Fi refuzat, motiv %d\n", info.wifi_sta_disconnected.reason); }
  });
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  // 13 dBm: 8,5 era prea slab in cutie (motiv 34), 19,5 mai rau (alimentarea nu tine varfurile).
  // 802.11b-only a fost incercat pe 1 dec: acasa pierdea 74% din ping-uri chiar fara muzica, deci b/g/n normal.
  WiFi.setTxPower(WIFI_POWER_13dBm);
  WiFi.setAutoReconnect(false);   // schimbam singuri antena
  qIn = xQueueCreate(24, sizeof(Intrare));
  qOut = xQueueCreate(24, sizeof(Iesire));
  scaneazaWifi();
  // Biblioteca WebSocket asteapta uneori in bucle fara pauza (antetul HTTP). Cu prioritate 0 (cat IDLE) isi
  // imparte nucleul cu IDLE, deci paznicul (task watchdog) e hranit si placa nu se mai reporneste;
  // Wi-Fi-ul si lwIP au prioritate mult mai mare, deci nu stau dupa ea.
  xTaskCreatePinnedToCore(taskRetea, "retea", 6144, nullptr, tskIDLE_PRIORITY, nullptr, 0);
}

// Mac-ul isi schimba IP-ul de la o retea la alta: il cautam dupa nume (mDNS), altfel IP-ul din secrets.h
String adresaServer() {
  static bool mdnsPornit = false;
  if (!mdnsPornit) mdnsPornit = MDNS.begin("lerna");
  for (int i = 0; i < 3; i++) {
    IPAddress ip = MDNS.queryHost(SERVER_MDNS, 1500);
    if (ip != IPAddress(0, 0, 0, 0)) { Serial.printf("serverul (%s.local) e la %s\n", SERVER_MDNS, ip.toString().c_str()); return ip.toString(); }
  }
  Serial.printf("nu gasesc %s.local, incerc %s\n", SERVER_MDNS, SERVER_HOST);
  return SERVER_HOST;
}

void reteaLoop() {
  static uint32_t tRefuz;
  if (scanPornit) {
    int n = WiFi.scanComplete();
    if (n >= 0 || n == WIFI_SCAN_FAILED) { scanPornit = false; alegeDinScanare(n < 0 ? 0 : n); }
  } else if (!nAntene && WiFi.status() != WL_CONNECTED && millis() - tScan > 15000) scaneazaWifi(true);
  static uint32_t tMem;
  if (millis() - tMem > (jurnalWs ? 1000 : 20000)) { tMem = millis(); Serial.printf("mem %u wifi %d ws %d rssi %d gol %ums | %s\n", ESP.getFreeHeap(), WiFi.status(), wsOk, WiFi.RSSI(), golMax, stareSunet().c_str()); golMax = 0; }
  if (nAntene && WiFi.status() != WL_CONNECTED && refuzuri >= 4 && millis() - tRefuz > 1000) { tRefuz = millis(); legaAntena(antenaCrt + 1); }
  // a cazut Wi-Fi-ul si nu se mai leaga singur: reincercam la 8 s
  if (nAntene && WiFi.status() != WL_CONNECTED && millis() - tLegare > 8000) { Serial.println("Wi-Fi pierdut, reincerc"); legaAntena(nAntene > 1 ? antenaCrt + 1 : antenaCrt); }
  if (!wifiOk && WiFi.status() == WL_CONNECTED) {
    wifiOk = true;
    Serial.printf("Wi-Fi ok, IP %s\n", WiFi.localIP().toString().c_str());
    configTzTime("EET-2EEST,M3.5.0/3,M10.5.0/4", "pool.ntp.org", "time.google.com");
    serverIP = adresaServer();
    ws.begin(serverIP.c_str(), SERVER_PORT, "/ws/device");
    ws.onEvent(wsEvent);
    ws.setReconnectInterval(2500);
    ws.enableHeartbeat(10000, 7000, 3);   // ~25 s fara raspuns pana renunta (4 s x 2 rupea legatura la orice sughit)
  }
  if (wifiOk && WiFi.status() != WL_CONNECTED) { wifiOk = false; wsOk = false; }
  // are Wi-Fi, dar serverul nu raspunde: incercam cealalta antena
  static uint32_t tWifiOk;
  static bool salvata = false;
  if (!wifiOk) tWifiOk = millis();
  if (wifiOk && !wsOk && nAntene > 1 && millis() - tWifiOk > 12000) {
    Serial.println("serverul nu raspunde pe antena asta, o schimb");
    wifiOk = false; ws.disconnect(); tWifiOk = millis();
    legaAntena(antenaCrt + 1);
  }
  if (wsOk && !salvata && nAntene) { salvata = true; mem.putBytes("antena", antene[antenaCrt].bssid, 6); }
  // ce a pus firul ecranului de trimis
  Iesire e;
  while (xQueueReceive(qOut, &e, 0) == pdTRUE) {
    if (e.tip == 0) { if (wsOk) ws.sendTXT(e.txt); free(e.txt); }
    else if (e.tip == 1) { if (wsOk) ws.sendBIN((uint8_t *)inel[e.idx], 640); __atomic_sub_fetch(&blocInZbor, 1, __ATOMIC_SEQ_CST); }
    else { if (wsOk) ws.sendTXT("{\"t\":\"ptt\",\"state\":\"up\"}"); xSemaphoreGive(gataTrimis); }
  }
  if (wifiOk) { uint32_t tw = millis(); ws.loop(); if (millis() - tw > 500) Serial.printf("LENT ws.loop %u ms\n", millis() - tw); }
  sunetLoop();   // muzica (HTTP), tot pe firul de retea
  // Refacere in trepte: Wi-Fi bun, dar serverul nu se mai leaga (biblioteca uneori nu mai incearca deloc)
  static uint32_t tWsJos, tPas;
  static int pas = 0;
  if (wsOk || (!wifiOk && pas < 2)) { tWsJos = millis(); pas = 0; }
  else {
    uint32_t jos = millis() - tWsJos;
    if (pas == 0 && jos > 12000) {
      pas = 1;
      WiFiClient c;
      bool merge = c.connect(serverIP.c_str(), SERVER_PORT, 2000);
      c.stop();
      Serial.printf("serverul nu revine de 12 s (test TCP %s, mem %u): repornesc legatura\n", merge ? "ok" : "esuat", ESP.getFreeHeap());
      ws.disconnect();
      if (merge) ws.begin(serverIP.c_str(), SERVER_PORT, "/ws/device");
      else tWsJos = millis() - 46000;   // nici TCP simplu nu merge: Wi-Fi-ul e intr-o stare proasta, il refacem acum
    } else if (pas == 1 && jos > 45000) {
      pas = 2;
      Serial.println("serverul nu revine de 45 s: refac Wi-Fi-ul");
      muzicaOpreste();
      ws.disconnect();
      wifiOk = false;
      WiFi.disconnect();
      if (nAntene) legaAntena(antenaCrt); else scaneazaWifi(true);
    } else if (pas == 2 && jos > 60000) {
      // fara repornirea placii (in demo aparea ecranul alb + "lerna" din senin): luam treptele de la capat
      Serial.println("serverul nu revine de 1 minut: reiau incercarile, fara repornire");
      pas = 0; tWsJos = millis();
    }
  }
}

void taskRetea(void *) {
  for (;;) {
    reteaLoop();
    vTaskDelay(1);
  }
}

// firul ecranului: aplica ce a venit de la server; nu atinge niciodata reteaua direct
void voceLoop() {
  static uint32_t tTrecere;
  uint32_t gol = tTrecere ? millis() - tTrecere : 0;
  tTrecere = millis();
  if (gol > golMax) golMax = gol;
  Intrare in;
  for (int k = 0; k < 8 && qIn && xQueueReceive(qIn, &in, 0) == pdTRUE; k++) { primeste(in.p, in.len); free(in.p); }
  voceCoada();
  if (tSubFin && millis() > tSubFin && subtitlu.length() && !canta) { subtitlu = ""; tSubFin = 0; deRedServer = true; }
}

// ---------------- vorbitul: A tinut ----------------
// Mostrele se citesc pe nucleul 1 la 16 kHz; firul de retea trimite blocurile, taskUnda deseneaza unda vocii,
// ca citirea sa nu stea nici dupa Wi-Fi, nici dupa ecran.
QueueHandle_t qUnda;           // nivelul fiecarui bloc, pentru unda
volatile bool undaPornita = false, undaLucreaza = false;
const int UX = 26, UY = 66, UW = 108, UH = 34;   // zona undei

// Ca pe simulator (Screen.tsx Listen): 15 bare in oglinda fata de mijloc, urca repede si coboara lin,
// plus o unduire care merge dupa ceas (nu dupa cate cadre desenam). Linistea camerei e urmarita din mers
// (MAX9814 isi ridica singur volumul in liniste), ca in liniste barele sa stea jos, nu sa tremure.
float istUnda[8];       // ultimele niveluri (0..1), cel mai nou in [0]; bara la distanta d de mijloc ia nivelul de acum d blocuri
float linisteUnda = -1, barUnda[15];

void nivelUnda(int nivel) {   // la fiecare bloc de 20 ms
  if (linisteUnda < 0) linisteUnda = nivel;
  // linistea coboara repede spre un nivel mai mic si urca foarte incet (vorbitul nu o trage in sus)
  linisteUnda += (nivel - linisteUnda) * (nivel < linisteUnda ? 0.3f : 0.004f);
  float L = constrain((nivel - linisteUnda * 1.6f - 150) / 3000.0f, 0.0f, 1.0f);
  L = sqrtf(L);   // vocile slabe se vad si ele
  for (int i = 7; i > 0; i--) istUnda[i] = istUnda[i - 1];
  istUnda[0] = L;
}

void desenUnda(bool reset) {
  if (reset) { for (int i = 0; i < 8; i++) istUnda[i] = 0; for (int i = 0; i < 15; i++) barUnda[i] = 0; linisteUnda = -1; }
  // direct in panza ecranului (cat vorbesti, firul ecranului nu deseneaza), apoi doar zona undei pe ecran
  fundalZona(UX, UY, UW, UH);
  float t = millis() / 90.0f;
  for (int i = 0; i < 15; i++) {
    int d = abs(i - 7);
    float forma = 1.0f - d * 0.06f;
    float tinta = istUnda[min(d, 7)] * forma * (0.72f + 0.28f * sinf(t - d * 0.9f));
    barUnda[i] += (tinta - barUnda[i]) * (tinta > barUnda[i] ? 0.6f : 0.18f);
    int h = 4 + (int)(min(1.0f, barUnda[i]) * (UH - 4) + 0.5f);
    cv->fillRoundRect(UX + 2 + i * 7, UY + (UH - h) / 2, 4, h, 2, MINT);
  }
  trimite(UX, UY, UW, UH);
}

void taskUnda(void *) {
  int nivel;
  uint32_t tDesen = 0;
  for (;;) {
    if (xQueueReceive(qUnda, &nivel, portMAX_DELAY) != pdTRUE) continue;
    undaLucreaza = true;
    __sync_synchronize();
    if (undaPornita) {
      nivelUnda(nivel);
      if (millis() - tDesen >= 33) { tDesen = millis(); desenUnda(false); }
    }
    undaLucreaza = false;
  }
}

void ochiMari(int cx, int cy, int w, int h, int gap, int dx, int dy) {
  cv->fillRoundRect(cx - gap / 2 - w + dx, cy - h / 2 + dy, w, h, w / 2, INK);
  cv->fillRoundRect(cx + gap / 2 + dx, cy - h / 2 + dy, w, h, w / 2, INK);
}

void desenAscult() {
  fundal(); baraStatus(true);
  ochiMari(80, 40, 11, 36, 10, 0, 0);
  scrieStil("te ascult...", 3, 108, 22, MINT, 1, 0, 10, 1 | 4);
  trimite(0, 0, W, H);
}

// ce trebuie pentru vorbit, luat din memorie la pornire (cand memoria e inca libera), nu la prima apasare pe A
void pregatesteVorbit() {
  if (qUnda) return;
  qUnda = xQueueCreate(16, sizeof(int));
  gataTrimis = xSemaphoreCreateBinary();
  xTaskCreatePinnedToCore(taskUnda, "unda", 3072, nullptr, 1, nullptr, 0);
  Serial.printf("vorbit pregatit (memorie %u)\n", ESP.getFreeHeap());
}

void vorbeste() {
  if (!wsOk) return;
  pregatesteVorbit();
  golesteCoada(); subtitlu = ""; auzit = ""; suna = false;
  voceOpreste();
  trimiteTXT("{\"t\":\"ptt\",\"state\":\"down\"}");
  stare = SERVER;
  ecran.clear(); ecran["view"] = "listen";
  desenAscult();
  desenUnda(true);
  xQueueReset(qUnda);
  undaPornita = true;
  float dc = 0;
  for (int i = 0; i < 64; i++) dc += analogRead(PIN_MIC);
  dc /= 64;
  uint32_t t0 = millis(), urm = micros();
  int bloc = 0;
  while ((digitalRead(PINI[BA]) == LOW || millis() < tinutFalsPana || millis() - t0 < 200) && millis() - t0 < 30000 && wsOk) {
    int16_t *b = inel[bloc];
    long sumAbs = 0;
    for (int i = 0; i < 320; i++) {
      while ((int32_t)(micros() - urm) < 0) {}
      urm += (i & 1) ? 63 : 62;                 // 62,5 us = 16 kHz
      int raw = analogRead(PIN_MIC);
      dc += (raw - dc) * 0.002f;
      int v = (int)((raw - dc) * 10);
      b[i] = constrain(v, -32000, 32000);
      sumAbs += abs(b[i]);
    }
    int nivel = sumAbs / 320;
    xQueueSend(qUnda, &nivel, 0);
    // blocul pleaca la firul de retea; daca reteaua sta, nu suprascriem blocuri netrimise (pierdem blocul asta)
    Iesire e = {1, (int8_t)bloc, nullptr};
    if (blocInZbor < NBL - 1 && xQueueSend(qOut, &e, 0) == pdTRUE) { __atomic_add_fetch(&blocInZbor, 1, __ATOMIC_SEQ_CST); bloc = (bloc + 1) % NBL; }
  }
  undaPornita = false;
  __sync_synchronize();
  while (undaLucreaza) delay(1);   // taskUnda termina desenul inainte sa desenam noi
  xSemaphoreTake(gataTrimis, 0);
  Iesire gata = {2, 0, nullptr};
  xQueueSend(qOut, &gata, pdMS_TO_TICKS(1000));
  xSemaphoreTake(gataTrimis, pdMS_TO_TICKS(2000));
  tinut[BA] = digitalRead(PINI[BA]) == LOW; tSchimb[BA] = millis();
  tActiv = millis(); tThink = millis();
  ecran.clear(); ecran["view"] = "think";
  deRedServer = true;
}

// ---------------- ecranele serverului ----------------
uint16_t culoareTitlu() {
  const char *k = ecran["kind"] | "info";
  if (!strcmp(k, "result")) {
    const char *v = ecran["verdict"] | "";
    return !strcmp(v, "corect") ? MINT : !strcmp(v, "partial") ? AMBER : ROZ;
  }
  if (!strcmp(k, "explain")) return SKY;
  if (!strcmp(k, "help")) return ROZ;
  return AMBER;
}

void vCard() {
  const char *k = ecran["kind"] | "info";
  bool explica = !strcmp(k, "explain");
  int y = 15;
  y += 10 * scrieStil(ecran["title"] | "", 8, y, 20, culoareTitlu(), 2, 0, 10, 1 | 2);
  const char *footer = ecran["footer"] | "";
  int jos = footer[0] ? 113 : 125;
  if (footer[0]) {   // pe un rand: gros daca incape, altfel subtire
    bool accent = explica || !strcmp(k, "result");
    decodeaza(footer, false);
    bool gros = accent && nGl * 7 <= 154;
    scrieStil(footer, gros ? 3 : 5, 116, gros ? 22 : 25, accent ? AMBER : GRI_STATUS, 1, 0, 10, gros ? 1 : 0);
  }
  const char *body = ecran["body"] | "";
  int y0 = y + 3, inalt = jos - y0;
  if (explica) {   // text care creste propozitie cu propozitie; SUS/JOS deruleaza
    int viz = inalt / 10;
    randuriCard = scrieUtf(body, 0, -1000, 24, 0, 0, 0, 10);
    int maxS = max(0, randuriCard - viz);
    if (!scrollManual) scrollCard = maxS;
    scrollCard = constrain(scrollCard, 0, maxS);
    scrieUtf(body, 8, y0, 24, TEXT_CORP, viz, scrollCard, 10);
    if (maxS) {
      int h = max(6, inalt * viz / randuriCard), yy = y0 + (inalt - h) * scrollCard / maxS;
      cv->fillRect(W - 3, yy, 2, h, SKY);
    }
    return;
  }
  // intrebare, rezultat, formula, ajutor: text mare si gros, la mijloc pe verticala; daca nu incape, text mic
  uint16_t col = !strcmp(k, "formula") ? SKY : !strcmp(k, "result") ? TEXT_CORP : ALB;
  int n = scrieMare(body, 8, 0, 146, 0, 99, false, 16);
  if (n * 16 <= inalt) scrieMare(body, 8, y0 + (inalt - n * 16) / 2, 146, col, n, false, 16);
  else {
    randuriCard = scrieUtf(body, 0, -1000, 24, 0, 0, 0, 10);
    int viz = inalt / 10, maxS = max(0, randuriCard - viz);
    scrollCard = constrain(scrollCard, 0, maxS);
    scrieStil(body, 8, y0 + max(0, (inalt - randuriCard * 10) / 2), 24, col, viz, scrollCard, 10, 0);
  }
}

void vTalk() {
  ochiMari(80, 22, 10, 17, 11, 0, 0);
  const char *t = ecran["text"] | "";
  int n = scrieMare(t, 6, 0, 148, 0, 99, true, 16);
  if (n <= 5) scrieMare(t, 6, 34 + (5 - n) * 8, 148, INK, 5, true, 16);
  else scrieStil(t, 2, 36, 26, INK, 8, 0, 11, 4);
}

void vThink() {
  ochiMari(80, 42, 10, 17, 11, 5, -5);
  uint32_t ms = millis();
  for (int i = 0; i < 3; i++) {
    float f = sinf((ms / 1000.0f + i * 0.15f) * 6.283f);
    int dy = f > 0 ? (int)(f * 3) : 0;
    cv->fillCircle(66 + i * 14, 70 - dy, 3, f > 0 ? AMBER : tft.color565(110, 80, 40));
  }
  if (auzit.length()) {
    String s = "\"" + auzit + "\"";
    scrieStil(s.c_str(), 2, 92, 26, GRI_STATUS, 3, 0, 10, 4);
  }
}

void inel2(int cx, int cy, int r, float frac, uint16_t c) {
  for (float a = 0; a < frac * 360; a += 1.5f) {
    float rad = a * 0.0174533f;
    cv->fillCircle(cx + r * sinf(rad), cy - r * cosf(rad), 2, c);
  }
}

void vTimer() {
  timeval tv; gettimeofday(&tv, nullptr);
  double acumMs = tv.tv_sec * 1000.0 + tv.tv_usec / 1000;
  long ramas = max(0L, (long)(((ecran["ends_at"] | 0.0) - acumMs) / 1000 + 0.999));
  int total = max(1, (int)(ecran["total"] | 60));
  int cy = 62;
  inel2(80, cy, 42, 1.0f, INEL);
  if (ramas > 0) inel2(80, cy, 42, (float)ramas / total, MINT);
  char s[12]; snprintf(s, sizeof(s), "%02ld:%02ld", ramas / 60, ramas % 60);
  cv->setFont(&FreeMonoBold12pt7b); cv->setTextSize(1); cv->setTextColor(INK);
  int16_t x1, y1; uint16_t w, h;
  cv->getTextBounds(s, 0, 0, &x1, &y1, &w, &h);
  cv->setCursor((W - w) / 2 - x1, cy + 7); cv->print(s);
  cv->setFont();
  if (!subtitlu.length()) scrieStil(ecran["label"] | "", 2, 114, 26, GRI_STATUS, 1, 0, 10, 4);
}

void vList() {
  int y = 15;
  y += 10 * scrieStil(ecran["title"] | "", 8, y, 20, AMBER, 1, 0, 10, 1 | 2) + 3;
  for (JsonObject it : ecran["items"].as<JsonArray>()) {
    if (y > 112) break;
    bool f = it["done"] | false;
    cv->fillCircle(10, y + 3, 2, f ? GRI_STATUS : MINT);
    scrieStil(it["text"] | "", 16, y, 23, f ? GRI_STATUS : INK, 1, 0, 10, 0);
    const char *sub = it["sub"] | "";
    if (sub[0] && y + 10 <= 112) { y += 10; scrieUtf(sub, 16, y, 23, GRI_STATUS, 1, 0, 10); }
    y += 13;
  }
}

// Ecranul de muzica sta pe ecran cat canta piesa: titlu, artist, bare care salta dupa muzica,
// bara de progres si timpul (cat s-a cantat / cat are piesa). Partea de jos se redeseneaza singura (loopServer).
const int MUZ_Y = 76;   // de aici in jos se anima
float muzIst[10], muzBar[19], muzVarf = 20;

void vMusicJos() {
  // barele: nivelul muzicii, din mijloc spre margini (ca unda vocii), urca repede si coboara lin
  float n = muzPauza ? 0 : oglinda ? (millis() - tOglMuz < 1500 ? 55.0f + 45.0f * sinf(millis() / 173.0f) * sinf(millis() / 91.0f) : 0) : (float)muzNivel;
  muzVarf = max(n, muzVarf * 0.995f); if (muzVarf < 12) muzVarf = 12;
  for (int i = 9; i > 0; i--) muzIst[i] = muzIst[i - 1];
  muzIst[0] = sqrtf(min(1.0f, n / muzVarf));   // radacina: si pasajele mai linistite se vad
  float t = millis() / 110.0f;
  for (int i = 0; i < 19; i++) {
    int d = abs(i - 9);
    float tinta = muzIst[d] * (1.0f - d * 0.04f) * (0.7f + 0.3f * sinf(t - d * 0.8f));
    muzBar[i] += (tinta - muzBar[i]) * (tinta > muzBar[i] ? 0.6f : 0.2f);
    int h = 3 + (int)(min(1.0f, muzBar[i]) * 19 + 0.5f);
    cv->fillRoundRect(14 + i * 7, MUZ_Y + 2 + (22 - h) / 2, 4, h, 2, d < 3 ? AMBER : d < 6 ? ROZ : SKY);
  }
  // progresul
  int dur = ecran["duration"] | 0;
  uint32_t sec = muzCantat / SR;
  if (dur > 0 && (int)sec > dur) sec = dur;
  cv->fillRoundRect(8, 104, 144, 4, 2, INEL);
  if (dur > 0) {
    int w = max(4, (int)(144L * sec / dur));
    cv->fillRoundRect(8, 104, w, 4, 2, AMBER);
    cv->fillCircle(8 + w - 2, 105, 3, INK);
  }
  char a[8], b[12];
  snprintf(a, sizeof(a), "%lu:%02lu", (unsigned long)(sec / 60), (unsigned long)(sec % 60));
  if (muzPauza) snprintf(b, sizeof(b), "pauză");
  else if (dur > 0) snprintf(b, sizeof(b), "%d:%02d", dur / 60, dur % 60);
  else b[0] = 0;
  scrieUtf(a, 8, 113, 10, GRI_STATUS, 1, 0, 10);
  int lb = muzPauza ? 5 : strlen(b);
  scrieUtf(b, 152 - lb * 6, 113, 10, muzPauza ? AMBER : GRI_STATUS, 1, 0, 10);
}

// volumul: SUS/JOS cat canta muzica sau vorbeste Lerna; se vede 1,5 s o bara peste ecran
uint32_t tVolum = 0;
void schimbaVolum(int pas) {
  int v = constrain((int)(volum * 100 + 0.5f) + pas, 0, 100);
  volum = v / 100.0f;
  mem.putUChar("volum", v);
  tVolum = millis() + 1500;
  Serial.printf("volum %d%%\n", v);
  deRedServer = true;
}
void desenVolum() {
  if (millis() > tVolum) return;
  int v = (int)(volum * 100 + 0.5f);
  cv->fillRoundRect(20, 44, 120, 40, 8, FUNDAL);
  cv->drawRoundRect(20, 44, 120, 40, 8, AMBER);
  char t[16]; snprintf(t, sizeof(t), "volum %d%%", v);
  scrieStil(t, 0, 50, 26, AMBER, 1, 0, 10, 1 | 4);
  cv->fillRoundRect(30, 66, 100, 6, 3, INEL);
  if (v) cv->fillRoundRect(30, 66, max(6, v), 6, 3, MINT);
}

void vMusic() {
  scrieStil("MUZICĂ", 8, 15, 20, AMBER, 1, 0, 10, 1);
  scrieMare(ecran["title"] | "", 8, 30, 146, INK, 2, false, 16);
  scrieUtf(ecran["artist"] | "", 8, 64, 24, GRI_STATUS, 1, 0, 10);
  vMusicJos();
}

// cat canta muzica, fata/ecranul gol se intoarce la ecranul de muzica
bool laMuzica() {
  if (!muzActiv || muzEcran.isNull()) return false;
  ecran = muzEcran;
  stare = SERVER;
  tActiv = millis();
  deRedServer = true;
  return true;
}

void vCalendar() {
  char s[40]; snprintf(s, sizeof(s), "%s %d", (const char *)(ecran["month_name"] | ""), (int)(ecran["year"] | 0));
  scrieStil(s, 6, 14, 22, AMBER, 1, 0, 10, 1 | 2);
  const char *Z = "LMMJVSD";
  for (int i = 0; i < 7; i++) { char z[2] = {Z[i], 0}; scrieUtf(z, 9 + i * 21, 25, 2, GRI_STATUS, 1, 0, 10); }
  int prima = ecran["first_weekday"] | 0, zile = ecran["days"] | 30, ales = ecran["selected"] | 0;
  tm t = acum();
  bool lunaAsta = (ecran["month"] | 0) == t.tm_mon + 1 && (ecran["year"] | 0) == t.tm_year + 1900;
  for (int d = 1; d <= zile; d++) {
    int k = prima + d - 1, x = (k % 7) * 21 + 5, y = 35 + (k / 7) * 11;
    char n[4]; snprintf(n, sizeof(n), "%d", d);
    if (d == ales) cv->fillRoundRect(x - 1, y - 1, 17, 10, 3, AMBER);
    else if (lunaAsta && d == t.tm_mday) cv->drawRoundRect(x - 1, y - 1, 17, 10, 3, INK);
    scrieUtf(n, x + (d < 10 ? 5 : 2), y, 2, d == ales ? PE_PORT : INK, 1, 0, 10);
    JsonArray m = ecran["marks"][String(d)];
    int j = 0;
    for (JsonVariant v : m) {
      const char *kk = v | "";
      uint16_t c = !strcmp(kk, "test") ? ROZ : !strcmp(kk, "tema") ? SKY : !strcmp(kk, "obiectiv") ? MINT : AMBER;
      cv->fillRect(x + 4 + j * 3, y + 9, 2, 1, c); j++;
    }
  }
  int y = 35 + 6 * 11;
  int n = 0;
  for (JsonObject it : ecran["items"].as<JsonArray>()) {
    if (n++ >= 2) break;
    scrieUtf(it["text"] | "", 6, y + 1, 25, INK, 1, 0, 10);
    y += 10;
  }
  if (!n) scrieUtf(ecran["day_title"] | "", 6, y + 1, 25, GRI_STATUS, 1, 0, 10);
}

void vAlarm() {
  // fundalul pulseaza intre bleumarin si maro-roscat (fara boxe, asta e soneria)
  float p = suna ? 0.5f + 0.5f * sinf(millis() / 1000.0f * 6.283f) : 0;
  uint16_t bg = tft.color565(14 + 39 * p, 17 + 16 * p, 22 + 4 * p);   // bleumarin -> maro-roscat (.v-alarm)
  cv->fillScreen(bg);
  baraStatus(true);
  int sw = suna ? ((millis() / 250) % 2 ? 2 : -2) : 0;
  clopotel(80 + sw, 26, 8);
  const char *ora = ecran["time"] | "";
  cv->setFont(&FreeSansBold24pt7b); cv->setTextSize(1); cv->setTextColor(ALB);
  int16_t x1, y1; uint16_t w, h;
  cv->getTextBounds(ora, 0, 0, &x1, &y1, &w, &h);
  cv->setCursor((W - w) / 2 - x1, 76); cv->print(ora);
  cv->setFont();
  scrieMare(ecran["label"] | "", 4, 80, 152, AMBER, 1, true, 16);
  scrieStil(ecran["footer"] | "apasă orice buton", 1, 106, 22, AMBER, 2, 0, 10, 1 | 4);
}

void desenServer() {
  const char *v = ecran["view"] | "face";
  if (!strcmp(v, "alarm")) vAlarm();
  else {
    fundal();
    baraStatus(true);
    if (!strcmp(v, "talk")) vTalk();
    else if (!strcmp(v, "card")) vCard();
    else if (!strcmp(v, "think")) vThink();
    else if (!strcmp(v, "timer")) vTimer();
    else if (!strcmp(v, "list")) vList();
    else if (!strcmp(v, "music")) vMusic();
    else if (!strcmp(v, "calendar")) vCalendar();
    else if (!strcmp(v, "listen")) { ochiMari(80, 40, 11, 36, 10, 0, 0); scrieStil("te ascult...", 3, 108, 22, MINT, 1, 0, 10, 1 | 4); }
  }
  // banda de jos, ca .lcd-sub; nu peste carduri: pe 160x128 acoperea intrebarea si „Ține A apăsat” (vocea citeste oricum cardul)
  if (subtitlu.length() && strcmp(v, "card")) {
    int r = min(3, scrieUtf(subtitlu.c_str(), 0, -1000, 25, 0, 0, 0, 10));
    int y = H - r * 10 - 5;
    cv->fillRect(0, y - 3, W, H - y + 3, FUNDAL);
    cv->drawFastHLine(0, y - 3, W, LINIE);
    int tot = scrieUtf(subtitlu.c_str(), 0, -1000, 25, 0, 0, 0, 10);
    scrieStil(subtitlu.c_str(), 5, y, 25, TEXT_CORP, 3, max(0, tot - 3), 10, 0);
  }
  if (millis() < tFlash) { cv->drawRoundRect(0, 0, W, H, 4, AMBER); cv->drawRoundRect(1, 1, W - 2, H - 2, 4, AMBER); }
  desenVolum();
  trimite(0, 0, W, H);
}

void loopServer() {
  const char *v = ecran["view"] | "face";
  if (apasat[BA]) { if (wsOk) vorbeste(); else laFata(); return; }
  if (suna || !strcmp(v, "alarm")) {
    for (int i = 0; i < NB; i++) if (apasat[i] && i != BA) { trimiteBtn(i == DR ? "right" : i == BB ? "B" : "left"); suna = false; deRedServer = true; break; }
  } else {
    if (apasat[BB]) {
      // B opreste tot pe loc (muzica si vocea), fara sa astepte serverul; serverul afla si el
      bool eraMuzica = muzActiv || muzCerere == 1;
      trimiteBtn("B"); golesteCoada(); subtitlu = ""; voceOpreste();
      if (eraMuzica) { muzCerere = 2; muzActiv = false; muzEcran.clear(); }
      laFata(M_FERICIT, 1200);
      return;
    }
    if (apasat[ST]) trimiteBtn("left");     // la muzica: piesa de dinainte
    if (apasat[DR]) trimiteBtn("right");    // la muzica: piesa urmatoare
    if (apasat[SUS] || apasat[JOS]) {
      if (!strcmp(v, "card")) { scrollManual = true; scrollCard += apasat[JOS] ? 3 : -3; deRedServer = true; }
      else if (!strcmp(v, "calendar")) trimiteBtn(apasat[JOS] ? "down" : "up");
      else schimbaVolum(apasat[SUS] ? 10 : -10);   // muzica, vorbit, timer, lista: volumul
    }
  }
  static uint32_t tAnim;
  bool anim = !strcmp(v, "timer") || !strcmp(v, "think") || !strcmp(v, "alarm") || tFlash;
  if (anim && millis() - tAnim > (strcmp(v, "think") ? 200u : 70u)) { tAnim = millis(); deRedServer = true; if (millis() > tFlash) tFlash = 0; }
  bool muzEc = !strcmp(v, "music");
  static uint32_t tMuz;
  if (muzEc && !deRedServer && millis() - tMuz > (subtitlu.length() ? 150u : 60u)) {
    tMuz = millis();
    if (subtitlu.length() || millis() < tFlash || millis() < tVolum + 100) deRedServer = true;   // cu subtitlu/volum: tot ecranul
    else { fundalZona(0, MUZ_Y, W, H - MUZ_Y); vMusicJos(); trimite(0, MUZ_Y, W, H - MUZ_Y); }   // doar barele si progresul
  }
  if (deRedServer) { deRedServer = false; desenServer(); }
  if (oglinda) return;   // in oglinda ecranul il schimba doar Chrome, nu ceasurile noastre
  if (!strcmp(v, "talk") && !cN && !canta && millis() - tUltimSeg > 6000) { if (!laMuzica()) laFata(M_FERICIT, 1500); }
  if (!strcmp(v, "think") && millis() - tThink > 60000) { if (!laMuzica()) laFata(M_CURIOS, 2000); }
  // piesa s-a terminat si nu vine alta (serverul n-a mai trimis nimic): inapoi la fata
  static uint32_t tFaraMuz;
  if (!muzEc || muzActiv || muzCerere) tFaraMuz = millis();
  else if (millis() - tFaraMuz > 4000) { muzEcran.clear(); laFata(M_FERICIT, 1500); return; }
  // fara server: ramane ce are sens fara el (card, timer, muzica care inca vine)
  if (!wsOk && strcmp(v, "card") && strcmp(v, "timer") && !(muzEc && muzActiv)) { if (!laMuzica()) laFata(); }
}
