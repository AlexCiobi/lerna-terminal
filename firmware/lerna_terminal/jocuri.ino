// Jocurile din meniu (copiate din lerna_joc): Quiz, Snake, Reactie
// ---------------- QUIZ ----------------
struct Intrebare { const char *q; const char *r[4]; int bun; };
const Intrebare INTREBARI[] = {
  {"Cat face 7 x 8?", {"54", "56", "58", "64"}, 1},
  {"Care e capitala Australiei?", {"Sydney", "Melbourne", "Canberra", "Perth"}, 2},
  {"Cine a scris poemul Luceafarul?", {"Eminescu", "Creanga", "Caragiale", "Slavici"}, 0},
  {"Care e formula apei?", {"CO2", "H2O", "O2", "NaCl"}, 1},
  {"Derivata lui x la patrat este:", {"x", "x^2", "2", "2x"}, 3},
  {"In ce an a avut loc Marea Unire?", {"1859", "1877", "1918", "1989"}, 2},
  {"Cate laturi are un hexagon?", {"5", "6", "7", "8"}, 1},
  {"Viteza luminii e aproximativ:", {"300 km/s", "3000 km/s", "30000 km/s", "300000 km/s"}, 3},
  {"Care e cea mai mica planeta din Sistemul Solar?", {"Marte", "Venus", "Mercur", "Pluto"}, 2},
  {"Cat este radical din 144?", {"11", "12", "13", "14"}, 1},
};
const int NQ = sizeof(INTREBARI) / sizeof(INTREBARI[0]);
const int RUNDA = 6;
int ordine[NQ], qIdx, qAles, qScor;
bool qRaspuns;

void desenIntrebare() {
  const Intrebare &q = INTREBARI[ordine[qIdx]];
  tft.fillScreen(NEGRU);
  antet("QUIZ", LERNA);
  char s[24]; snprintf(s, sizeof(s), "%d/%d  scor %d", qIdx + 1, RUNDA, qScor);
  text(s, 160 - 6 * strlen(s) - 4, 4, NEGRU);
  scrieRupt(q.q, 5, 22, 25, ALB);
  for (int i = 0; i < 4; i++) {
    int x = 4 + (i % 2) * 78, y = 68 + (i / 2) * 28;
    uint16_t fond = GRI_INCHIS, scris = ALB;
    if (qRaspuns) {
      if (i == q.bun) { fond = VERDE; scris = NEGRU; }
      else if (i == qAles) { fond = ROSU; scris = ALB; }
    } else if (i == qAles) { fond = LERNA; scris = NEGRU; }
    tft.fillRoundRect(x, y, 74, 24, 4, fond);
    int lung = strlen(q.r[i]);
    text(q.r[i], x + (74 - 6 * lung) / 2, y + 8, scris);
  }
}

void incepeQuiz() {
  stare = QUIZ;
  for (int i = 0; i < NQ; i++) ordine[i] = i;
  for (int i = NQ - 1; i > 0; i--) { int j = random(i + 1); int t = ordine[i]; ordine[i] = ordine[j]; ordine[j] = t; }
  qIdx = 0; qScor = 0; qAles = 0; qRaspuns = false;
  desenIntrebare();
}

void finalQuiz() {
  int best = mem.getInt("quiz", 0);
  if (qScor > best) { best = qScor; mem.putInt("quiz", best); }
  tft.fillScreen(NEGRU);
  antet("QUIZ - GATA", LERNA);
  char s[24]; snprintf(s, sizeof(s), "%d / %d", qScor, RUNDA);
  centrat("Scorul tau", 28, GRI);
  centrat(s, 44, qScor >= RUNDA - 1 ? VERDE : qScor >= RUNDA / 2 ? GALBEN : ROSU, 3);
  const char *msg = qScor == RUNDA ? "Perfect!" : qScor >= RUNDA - 2 ? "Foarte bine!" : qScor >= RUNDA / 2 ? "Bine, mai exerseaza" : "Mai incearca o data";
  centrat(msg, 78, ALB);
  snprintf(s, sizeof(s), "record: %d", best);
  centrat(s, 92, GRI);
  centrat("A = din nou   B = meniu", 116, GRI);
  qIdx = -1;
}

void loopQuiz() {
  if (apasat[BB]) { laMeniu(); return; }
  if (qIdx < 0) { if (apasat[BA]) incepeQuiz(); return; }
  if (!qRaspuns) {
    int vechi = qAles;
    if (apasat[ST] && qAles % 2 == 1) qAles--;
    if (apasat[DR] && qAles % 2 == 0) qAles++;
    if (apasat[SUS] && qAles >= 2) qAles -= 2;
    if (apasat[JOS] && qAles < 2) qAles += 2;
    if (qAles != vechi) desenIntrebare();
    if (apasat[BA]) {
      qRaspuns = true;
      if (qAles == INTREBARI[ordine[qIdx]].bun) qScor++;
      desenIntrebare();
    }
  } else if (apasat[BA]) {
    qIdx++; qAles = 0; qRaspuns = false;
    if (qIdx >= RUNDA) finalQuiz(); else desenIntrebare();
  }
}

// ---------------- SNAKE ----------------
const int CEL = 8, GX = 20, GY = 14, OY = 16;
const int MAXL = GX * GY;
int8_t sx[MAXL], sy[MAXL];
int sLung, sDir, sDirNou, fx, fy, sScor;
uint32_t sUltim, sPas;
bool sMort, sPauza;

void celula(int x, int y, uint16_t c) { tft.fillRect(x * CEL, OY + y * CEL, CEL - 1, CEL - 1, c); }

void scorSnake() {
  tft.fillRect(0, 0, W, 16, VERDE);
  char s[32]; snprintf(s, sizeof(s), "SNAKE  scor %d  record %d", sScor, mem.getInt("snake", 0));
  text(s, 5, 4, NEGRU);
}

bool peSarpe(int x, int y) {
  for (int i = 0; i < sLung; i++) if (sx[i] == x && sy[i] == y) return true;
  return false;
}

void mancareNoua() {
  do { fx = random(GX); fy = random(GY); } while (peSarpe(fx, fy));
  tft.fillCircle(fx * CEL + 3, OY + fy * CEL + 3, 3, ROSU);
}

void incepeSnake() {
  stare = SNAKE;
  tft.fillScreen(NEGRU);
  sLung = 4; sDir = sDirNou = 3; sScor = 0; sMort = false; sPauza = false; sPas = 180;
  for (int i = 0; i < sLung; i++) { sx[i] = 6 - i; sy[i] = 7; celula(sx[i], sy[i], i ? VERDE : GALBEN); }
  scorSnake();
  mancareNoua();
  sUltim = millis();
}

void loopSnake() {
  if (apasat[BB]) { laMeniu(); return; }
  if (sMort) { if (apasat[BA]) incepeSnake(); return; }
  if (apasat[BA]) { sPauza = !sPauza; if (sPauza) centrat("PAUZA", 64, ALB, 2); else { tft.fillRect(0, OY, W, H - OY, NEGRU); for (int i = 0; i < sLung; i++) celula(sx[i], sy[i], i ? VERDE : GALBEN); tft.fillCircle(fx * CEL + 3, OY + fy * CEL + 3, 3, ROSU); } }
  if (sPauza) return;
  // 0 sus, 1 jos, 2 stanga, 3 dreapta; nu te poti intoarce in tine
  if (apasat[SUS] && sDir != 1) sDirNou = 0;
  if (apasat[JOS] && sDir != 0) sDirNou = 1;
  if (apasat[ST] && sDir != 3) sDirNou = 2;
  if (apasat[DR] && sDir != 2) sDirNou = 3;
  if (millis() - sUltim < sPas) return;
  sUltim = millis();
  sDir = sDirNou;
  int nx = sx[0] + (sDir == 3) - (sDir == 2), ny = sy[0] + (sDir == 1) - (sDir == 0);
  bool creste = nx == fx && ny == fy;
  if (nx < 0 || ny < 0 || nx >= GX || ny >= GY || (peSarpe(nx, ny) && !(nx == sx[sLung - 1] && ny == sy[sLung - 1] && !creste))) {
    sMort = true;
    int best = mem.getInt("snake", 0);
    if (sScor > best) mem.putInt("snake", sScor);
    tft.fillRoundRect(20, 40, 120, 56, 6, GRI_INCHIS);
    centrat("GAME OVER", 48, ROSU, 2);
    char s[24]; snprintf(s, sizeof(s), "scor %d", sScor); centrat(s, 68, ALB);
    centrat("A = din nou  B = meniu", 82, GRI);
    scorSnake();
    return;
  }
  if (!creste) celula(sx[sLung - 1], sy[sLung - 1], NEGRU);
  else if (sLung < MAXL) sLung++;
  for (int i = sLung - 1; i > 0; i--) { sx[i] = sx[i - 1]; sy[i] = sy[i - 1]; }
  sx[0] = nx; sy[0] = ny;
  celula(sx[1], sy[1], VERDE);
  celula(nx, ny, GALBEN);
  if (creste) { sScor++; sPas = max(70, (int)sPas - 6); scorSnake(); mancareNoua(); }
}

// ---------------- REACTIE ----------------
enum { R_START, R_ASTEAPTA, R_ACUM, R_GATA };
int rFaza; uint32_t rT0, rTinta;

void ecranReactie(const char *titlu, const char *sub, uint16_t fond, uint16_t scris) {
  tft.fillScreen(fond);
  centrat(titlu, 44, scris, 2);
  centrat(sub, 72, scris);
}

void incepeReactie() {
  stare = REACTIE; rFaza = R_START;
  ecranReactie("REACTIE", "A cand ecranul e verde", GALBEN, NEGRU);
  char s[24]; snprintf(s, sizeof(s), "record: %d ms", mem.getInt("reactie", 0));
  if (mem.getInt("reactie", 0)) centrat(s, 92, NEGRU);
  centrat("A = start   B = meniu", 116, NEGRU);
}

void loopReactie() {
  if (apasat[BB]) { laMeniu(); return; }
  if (rFaza == R_START || rFaza == R_GATA) {
    if (apasat[BA]) { rFaza = R_ASTEAPTA; rTinta = millis() + random(1500, 4500); ecranReactie("ASTEAPTA...", "nu apasa inca", ROSU, ALB); }
  } else if (rFaza == R_ASTEAPTA) {
    if (apasat[BA]) { rFaza = R_GATA; ecranReactie("PREA DEVREME", "A = mai incearca", GRI_INCHIS, ALB); }
    else if (millis() >= rTinta) { rFaza = R_ACUM; tft.fillScreen(VERDE); centrat("ACUM!", 50, NEGRU, 3); rT0 = millis(); }
  } else if (rFaza == R_ACUM && apasat[BA]) {
    int ms = millis() - rT0;
    int best = mem.getInt("reactie", 0);
    bool record = best == 0 || ms < best;
    if (record) mem.putInt("reactie", ms);
    char s[24]; snprintf(s, sizeof(s), "%d ms", ms);
    rFaza = R_GATA;
    tft.fillScreen(NEGRU);
    centrat(s, 36, ms < 250 ? VERDE : ms < 350 ? GALBEN : ROSU, 3);
    centrat(record ? "RECORD NOU!" : ms < 250 ? "Reflexe de pilot" : ms < 350 ? "Bine" : "Mai rapid!", 70, ALB);
    snprintf(s, sizeof(s), "record: %d ms", record ? ms : best);
    centrat(s, 86, GRI);
    centrat("A = din nou   B = meniu", 116, GRI);
  }
}

