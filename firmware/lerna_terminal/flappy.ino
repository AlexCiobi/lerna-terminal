// Flappy cu vocea: Lerna urca cat timp vorbesti sau sufli in microfon si cade cand taci.
// Cu cat mai tare, cu atat urca mai repede. A = un salt (cand e galagie in camera). B = meniu.
// Microfonul MAX9814 isi da singur volumul mai incet dupa un sunet tare (si dupa clicul butoanelor),
// asa ca linistea de referinta se urmareste tot timpul: scade repede, creste incet.
// Pe Serial: "fl rms ... liniste ..." ca sa se poata regla.

enum { FL_START, FL_JOC, FL_GATA };
const int FL_TOP = 12, PIPE_W = 18, GOL_H = 50, BIRD_X = 34, BIRD_W = 14, BIRD_H = 12, NPIPE = 3, PAS_PIPE = 68;
const uint16_t TEAVA = AMBER, TEAVA_MARG = 0xC2A3;   // tevi portocalii, margine mai inchisa
int flFaza, flScor, flNivel;
float flRms, flLiniste = 50, flPutere;   // putere 0..1
float flY, flV, pX[NPIPE];
int pGol[NPIPE];
bool pTrecut[NPIPE], flTare, flAstept;
uint32_t flT, flTLog;

int nivelMicN(int n) {
  int mn = 4095, mx = 0;
  for (int i = 0; i < n; i++) { int v = analogRead(PIN_MIC); mn = min(mn, v); mx = max(mx, v); }
  return mx - mn;
}

// RMS pe 10 ms la 16 kHz
float rmsMic() {
  static int16_t b[160];
  long sum = 0;
  uint32_t urm = micros();
  for (int i = 0; i < 160; i++) { while ((int32_t)(micros() - urm) < 0) {} urm += 62; b[i] = analogRead(PIN_MIC); sum += b[i]; }
  float med = sum / 160.0f, sq = 0;
  for (int i = 0; i < 160; i++) sq += (b[i] - med) * (b[i] - med);
  return sqrtf(sq / 160);
}

void citesteMicFlappy() {
  float r = rmsMic();
  bool clic = false;
  for (int i = 0; i < NB; i++) if (tinut[i] || millis() - tSchimb[i] < 350) clic = true;   // clicul butonului nu e voce
  if (clic) r = min(r, flLiniste);
  flRms = r > flRms ? r : flRms * 0.7f + r * 0.3f;   // urca repede, coboara lin
  if (r < flLiniste) flLiniste = flLiniste * 0.9f + r * 0.1f;
  else flLiniste += (r - flLiniste) * 0.002f;
  flLiniste = constrain(flLiniste, 15.0f, 400.0f);
  // prag cu histerezis: porneste peste prag, se opreste abia sub 70% din el (vorbirea e sacadata)
  float prag = max(flLiniste * 2.5f, flLiniste + 35);
  if (!flTare && flRms > prag) flTare = true;
  else if (flTare && flRms < prag * 0.7f) flTare = false;
  float tinta = flTare ? constrain(0.35f + (flRms - prag) / (prag * 3), 0.35f, 1.0f) : 0;
  // urca repede, scade lin (~0,4 s), ca silabele sa nu-l zgaltaie
  flPutere = tinta > flPutere ? flPutere + (tinta - flPutere) * 0.6f : flPutere * 0.82f;
  if (flPutere < 0.03f) flPutere = 0;
  flNivel = (int)flRms;
  if (millis() - flTLog > 200) { flTLog = millis(); Serial.printf("fl rms %d liniste %d putere %d%%\n", (int)flRms, (int)flLiniste, (int)(flPutere * 100)); }
}

void desenPasare(int x, int y) {
  cv->fillRoundRect(x, y, BIRD_W, BIRD_H, 3, GRI_INCHIS);
  cv->drawRoundRect(x, y, BIRD_W, BIRD_H, 3, LERNA);
  cv->fillRoundRect(x + 3, y + 3, 3, 6, 1, CREM);
  cv->fillRoundRect(x + 8, y + 3, 3, 6, 1, CREM);
  if (flTare) {   // suflul de sub Lerna
    cv->drawFastHLine(x + 2, y + BIRD_H + 2, 4, LERNA);
    cv->drawFastHLine(x + 8, y + BIRD_H + 3, 4, LERNA);
  }
}

void desenMetru(int x, int y, int w) {
  float prag = max(flLiniste * 2.5f, flLiniste + 35);
  int plin = min(w, (int)(flRms * (w / 2) / prag));
  cv->fillRect(x, y, w, 4, INEL);
  cv->fillRect(x, y, plin, 4, flTare ? VERDE : GRI);
  cv->drawFastVLine(x + w / 2, y - 1, 6, GALBEN);   // pragul
}

void desenFundal() {
  fundal();
}

void desenFlappy() {
  desenFundal();
  for (int i = 0; i < NPIPE; i++) {
    int x = (int)pX[i];
    cv->fillRect(x, FL_TOP, PIPE_W, pGol[i] - FL_TOP, TEAVA);
    cv->fillRect(x - 2, pGol[i] - 5, PIPE_W + 4, 5, TEAVA_MARG);
    cv->fillRect(x, pGol[i] + GOL_H, PIPE_W, H - pGol[i] - GOL_H, TEAVA);
    cv->fillRect(x - 2, pGol[i] + GOL_H, PIPE_W + 4, 5, TEAVA_MARG);
  }
  desenPasare(BIRD_X, (int)flY);
  cv->fillRect(0, 0, W, FL_TOP, BANDA);
  char s[16]; snprintf(s, sizeof(s), "%d", flScor);
  cvText(s, 4, 2, INK);
  snprintf(s, sizeof(s), "rec %d", mem.getInt("flappy", 0));
  cvText(s, W - 6 * strlen(s) - 3, 2, GRI);
  desenMetru(52, 4, 56);
  if (flFaza == FL_GATA) {
    cv->fillRoundRect(22, 34, 116, 62, 6, 0x10A2);
    cv->drawRoundRect(22, 34, 116, 62, 6, AMBER);
    cvCentrat("Te-ai lovit!", 42, ROSU);
    snprintf(s, sizeof(s), "scor %d", flScor);
    cvCentrat(s, 58, INK);
    cvCentrat("A = din nou  B = meniu", 80, GRI);
  }
  trimite(0, 0, W, H);
}

void desenStartFlappy() {
  desenFundal();
  cv->fillRect(0, 0, W, FL_TOP, BANDA);
  cvText("Flappy cu vocea", 35, 16, INK);
  scrieStil("Ține un sunet lung (aaaa)", 0, 34, 26, GRI_DATA, 1, 0, 10, 4);
  scrieStil("sau fredonează: Lerna urcă", 0, 44, 26, GRI_DATA, 1, 0, 10, 4);
  int bob = (millis() / 120) % 8;
  desenPasare(73, 60 + (bob < 4 ? bob : 8 - bob) - (flTare ? 4 : 0));
  desenMetru(30, 86, 100);
  cvCentrat(flTare ? "te aud!" : "spune ceva", 94, flTare ? VERDE : GRI);
  cvCentrat("A = start   B = meniu", 116, GRI);
  trimite(0, 0, W, H);
}

void incepeFlappy() { stare = FLAPPY; flFaza = FL_START; flNivel = 0; }

void pornesteZborul() {
  desenFundal();
  cvCentrat("Liniste o clipa...", 60, CREM);
  trimite(0, 0, W, H);
  delay(400);   // trece clicul butonului
  float v[15];
  for (int i = 0; i < 15; i++) { v[i] = rmsMic(); delay(25); }
  for (int i = 1; i < 15; i++) { float x = v[i]; int j = i - 1; while (j >= 0 && v[j] > x) { v[j + 1] = v[j]; j--; } v[j + 1] = x; }
  flLiniste = constrain(v[5], 15.0f, 400.0f);   // mai jos de mijloc: linistea, nu un zgomot scurt
  Serial.printf("flappy: liniste %d\n", (int)flLiniste);
  flY = 50; flV = 0; flScor = 0; flNivel = 0; flRms = 0;
  for (int i = 0; i < NPIPE; i++) { pX[i] = W + 20 + i * PAS_PIPE; pGol[i] = random(FL_TOP + 10, H - GOL_H - 10); pTrecut[i] = false; }
  flFaza = FL_JOC; flT = millis(); flAstept = true; flTare = false; flPutere = 0;
}

void loopFlappy() {
  if (apasat[BB]) { laMeniu(); return; }
  citesteMicFlappy();
  if (flFaza == FL_START) {
    if (apasat[BA]) { pornesteZborul(); return; }
    desenStartFlappy();
    return;
  }
  if (flFaza == FL_GATA) {
    if (apasat[BA]) pornesteZborul();
    return;
  }
  uint32_t now = millis();
  float dt = min(0.06f, (now - flT) / 1000.0f);
  flT = now;
  if (flAstept) {   // pluteste pana scoti primul sunet (sau apesi A)
    flY = 50 + 3 * sinf(now / 200.0f);
    if (flPutere > 0 || apasat[BA]) flAstept = false;
    desenFlappy();
    return;
  }
  flV += 260 * dt;                   // gravitatia
  flV -= 680 * flPutere * dt;        // vocea il ridica, mai tare = mai repede
  if (apasat[BA]) flV = -130;
  flV = constrain(flV, -130.0f, 150.0f);
  flY += flV * dt;
  if (flY < FL_TOP) { flY = FL_TOP; flV = 0; }
  if (flY + BIRD_H > H) { flY = H - BIRD_H; flV = 0; }   // solul nu omoara, doar tevile
  float viteza = min(72.0f, 42 + flScor * 1.2f);
  bool mort = false;
  for (int i = 0; i < NPIPE; i++) {
    pX[i] -= viteza * dt;
    if (pX[i] < -PIPE_W - 2) { pX[i] += NPIPE * PAS_PIPE; pGol[i] = random(FL_TOP + 10, H - GOL_H - 10); pTrecut[i] = false; }
    if (!pTrecut[i] && pX[i] + PIPE_W < BIRD_X) { pTrecut[i] = true; flScor++; }
    // lovitura, cu 2 px de iertare
    bool peX = BIRD_X + BIRD_W - 2 > pX[i] && BIRD_X + 2 < pX[i] + PIPE_W;
    bool peY = flY + 2 < pGol[i] || flY + BIRD_H - 2 > pGol[i] + GOL_H;
    if (peX && peY) mort = true;
  }
  if (mort) {
    flFaza = FL_GATA;
    if (flScor > mem.getInt("flappy", 0)) mem.putInt("flappy", flScor);
  }
  desenFlappy();
}
