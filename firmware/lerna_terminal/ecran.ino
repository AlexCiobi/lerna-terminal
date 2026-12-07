// Ecranele dupa designul simulatorului (sim/src/styles.css), scalate de la 320x240 la 160x128:
// fundal bleumarin cu gradient, bara de sus (ora, "lerna" amber, semnal), text gros, accente amber/mint/sky/rose.

// fundalul cu gradient radial (#171b24 in mijloc, #0e1116 la margini, ca .lcd), calculat din doua tabele mici:
// distanta^2 = fx[x] + fy[y]. Inainte era un octet pe pixel (20 KB); memoria aia lipsea Wi-Fi-ului si cadea legatura.
uint16_t bgLut[65];
uint16_t bgFx[160], bgFy[128];   // ((x-80)/130)^2 si ((y-57)/85)^2, x1024
uint8_t bgSq[1025];              // distanta^2 (x1024, plafonat la 1024) -> pozitia in gradient (0..64)
bool bgGata = false;

void initFundal() {
  for (int i = 0; i <= 64; i++) { float t = i / 64.0f; bgLut[i] = tft.color565(23 - 9 * t, 27 - 10 * t, 36 - 14 * t); }
  for (int x = 0; x < W; x++) { float d = (x - 80) / 130.0f; bgFx[x] = (uint16_t)min(1024.0f, d * d * 1024 + 0.5f); }
  for (int y = 0; y < H; y++) { float d = (y - 57) / 85.0f; bgFy[y] = (uint16_t)min(1024.0f, d * d * 1024 + 0.5f); }
  for (int i = 0; i <= 1024; i++) bgSq[i] = (uint8_t)(sqrtf(i / 1024.0f) * 64 + 0.5f);
  bgGata = true;
}
uint16_t bgPx(int x, int y) { int q = bgFx[x] + bgFy[y]; return bgLut[bgSq[q > 1024 ? 1024 : q]]; }
void fundal() { fundalZona(0, 0, W, H); }
void fundalZona(int x, int y, int w, int h) {
  x = max(0, x); y = max(0, y); w = min(w, W - x); h = min(h, H - y);
  for (int r = 0; r < h; r++) {
    uint16_t *d = cv->getBuffer() + (y + r) * W + x;
    int fy = bgFy[y + r];
    for (int c = 0; c < w; c++) { int q = bgFx[x + c] + fy; d[c] = bgLut[bgSq[q > 1024 ? 1024 : q]]; }
  }
}

// ---------------- text ----------------
Gl gl[480];
int nGl;

void adaugaGl(uint8_t c, uint8_t m, int8_t dy) { if (nGl < 479) { gl[nGl].c = c; gl[nGl].mark = m; gl[nGl].dy = dy; nGl++; } }

// UTF-8 -> litere de desenat. ă = a + semn 1, â/î = a/i + semn 2, ș/ț = s/t + semn 3. mari = MAJUSCULE.
void decodeaza(const char *s, bool mari) {
  nGl = 0;
  int8_t dy = 0;
  const uint8_t *p = (const uint8_t *)s;
  while (*p) {
    uint32_t u;
    if (*p < 0x80) u = *p++;
    else if ((*p & 0xE0) == 0xC0 && p[1]) { u = ((p[0] & 0x1F) << 6) | (p[1] & 0x3F); p += 2; }
    else if ((*p & 0xF0) == 0xE0 && p[1] && p[2]) { u = ((p[0] & 0x0F) << 12) | ((p[1] & 0x3F) << 6) | (p[2] & 0x3F); p += 3; }
    else if ((*p & 0xF8) == 0xF0) { for (int k = 0; k < 4 && *p; k++) p++; continue; }   // emoji
    else { p++; continue; }
    if ((u == '_' || u == '^') && *p == '{') { dy = u == '_' ? 3 : -3; p++; continue; }
    if (u == '}' && dy) { dy = 0; continue; }
    uint8_t c = 0, m = 0;
    switch (u) {
      case 0x103: c = 'a'; m = 1; break;   case 0x102: c = 'A'; m = 1; break;
      case 0xE2: c = 'a'; m = 2; break;    case 0xC2: c = 'A'; m = 2; break;
      case 0xEE: c = 'i'; m = 2; break;    case 0xCE: c = 'I'; m = 2; break;
      case 0x219: case 0x15F: c = 's'; m = 3; break;  case 0x218: case 0x15E: c = 'S'; m = 3; break;
      case 0x21B: case 0x163: c = 't'; m = 3; break;  case 0x21A: case 0x162: c = 'T'; m = 3; break;
      case 0x221A: c = 0xFB; break;  case 0xB2: c = 0xFD; break;  case 0xB7: case 0x22C5: case 0x2022: c = 0xFA; break;
      case 0x2264: c = 0xF3; break;  case 0x2265: c = 0xF2; break;  case 0x3C0: c = 0xE3; break;  case 0xB1: c = 0xF1; break;
      case 0xB0: c = 0xF8; break;    case 0x3B1: c = 0xE0; break;   case 0x3B2: case 0xDF: c = 0xE1; break;
      case 0x3A3: c = 0xE4; break;   case 0x3C3: c = 0xE5; break;   case 0x3BC: case 0xB5: c = 0xE6; break;
      case 0x221E: c = 0xEC; break;  case 0xF7: c = 0xF6; break;    case 0x2192: c = 0x1A; break;  case 0x2190: c = 0x1B; break;
      case 0x2248: c = 0xF7; break;  case 0x3A9: c = 0xEA; break;   case 0x3B4: c = 0xEB; break;   case 0x3C6: c = 0xED; break;
      case 0x3B5: c = 0xEE; break;   case 0x3B8: c = 0xE9; break;   case 0x394: c = 0x7F; break;   case 0x3C4: c = 0xE7; break;
      case 0x2261: c = 0xF0; break;  case 0x2229: c = 0xEF; break;  case 0xD7: c = 'x'; break;
      case 0x25B6: c = 0x10; break;  case 0x25C0: c = 0x11; break;  case 0x25B2: c = 0x1E; break;  case 0x25BC: c = 0x1F; break;
      case 0x2212: case 0x2013: case 0x2014: c = '-'; break;
      case 0x201E: case 0x201C: case 0x201D: case 0xAB: case 0xBB: c = '"'; break;
      case 0x2018: case 0x2019: c = '\''; break;
      case 0x2026: adaugaGl('.', 0, dy); adaugaGl('.', 0, dy); c = '.'; break;
      case 0xE9: c = 0x82; break;  case 0xE8: c = 0x8A; break;  case 0xFC: c = 0x81; break;  case 0xF6: c = 0x94; break;
      case 0xE4: c = 0x84; break;  case 0xE7: c = 0x87; break;  case 0xF1: c = 0xA4; break;  case 0xE0: c = 0x85; break;
      case 0xE1: c = 0xA0; break;  case 0xF3: c = 0xA2; break;  case 0xFA: c = 0xA3; break;  case 0xED: c = 0xA1; break;
      case 0xB3: c = '3'; break;   case 0xB9: c = '1'; break;   case 0xA0: c = ' '; break;   case '\n': c = '\n'; break;
      default: if (u >= 32 && u < 127) c = u;
    }
    if (mari && c >= 'a' && c <= 'z') c -= 32;
    if (c) adaugaGl(c, m, dy);
  }
}

// o litera cu fontul mic (5x7); gros = desenata de doua ori, ca weight 800 din design
void desenGl(const Gl &g, int x, int y, uint16_t col, bool gros) {
  y += g.dy;
  uint8_t c = g.c, m = g.mark;
  if (c == 'a' && m == 2) { c = 0x83; m = 0; }   // â si î exista gata in fontul mic
  if (c == 'i' && m == 2) { c = 0x8C; m = 0; }
  if (c == 0xFA) { cv->fillRect(x + 2, y + 3, 2, 2, col); return; }   // punctul din mijloc (·)
  for (int k = 0; k <= (gros ? 1 : 0); k++) {
    int xx = x + k;
    cv->drawChar(xx, y, c, col, col, 1);
    int sus = (c >= 'A' && c <= 'Z') ? y - 3 : y;
    if (m == 1) { cv->drawPixel(xx + 1, sus, col); cv->drawPixel(xx + 3, sus, col); cv->drawPixel(xx + 2, sus + 1, col); }
    else if (m == 2) { cv->drawPixel(xx + 2, sus, col); cv->drawPixel(xx + 1, sus + 1, col); cv->drawPixel(xx + 3, sus + 1, col); }
    else if (m == 3) { cv->drawPixel(xx + 2, y + 8, col); cv->drawPixel(xx + 1, y + 9, col); }
  }
}

// stil: 1 gros, 2 MAJUSCULE, 4 centrat. Randuri de cel mult `lat` litere, rupte intre cuvinte;
// deseneaza randurile [sari, sari + maxR). Intoarce cate randuri are tot textul.
int scrieStil(const char *s, int x, int y, int lat, uint16_t col, int maxR, int sari, int pas, int stil) {
  decodeaza(s, stil & 2);
  cv->setFont(); cv->setTextSize(1); cv->cp437(true);
  int av = (stil & 1) ? 7 : 6;
  // randul nu iese din ecran: la gros (7 px/litera) 26 de litere aveau 182 px pe un ecran de 160
  if (y > -1000) lat = min(lat, (W - ((stil & 4) ? 4 : x) + 1) / av);
  int i = 0, rand = 0;
  while (i < nGl) {
    while (i < nGl && gl[i].c == ' ') i++;
    if (i >= nGl) break;
    int fin = min(nGl, i + lat), j = fin, urm = -1;
    for (int k = i; k < fin; k++) if (gl[k].c == '\n') { j = k; urm = k + 1; break; }
    if (urm < 0) {
      if (fin < nGl && gl[fin].c != ' ' && gl[fin].c != '\n') {
        int k = fin; while (k > i && gl[k].c != ' ') k--;
        j = k > i ? k : fin;
      }
      urm = j;
    }
    if (rand >= sari && rand < sari + maxR) {
      // centrat = pe mijlocul ecranului (latimea vizibila: ultima litera fara spatiul de dupa ea)
      int x0 = (stil & 4) ? (W - ((j - i) * av - 1)) / 2 : x;
      for (int k = i; k < j; k++) desenGl(gl[k], x0 + (k - i) * av, y + (rand - sari) * pas, col, stil & 1);
    }
    rand++;
    i = urm;
  }
  return rand;
}
int scrieUtf(const char *s, int x, int y, int lat, uint16_t col, int maxR, int sari, int pas) { return scrieStil(s, x, y, lat, col, maxR, sari, pas, 0); }

// ---------------- text mare (FreeSansBold9pt) cu diacritice desenate de mana ----------------
const GFXfont *FB = &FreeSansBold9pt7b;

int latMare(const Gl &g) { return (g.c >= 0x20 && g.c < 0x7F) ? FB->glyph[g.c - 0x20].xAdvance : 7; }

void desenMare(const Gl &g, int x, int base, uint16_t col) {
  if (!(g.c >= 0x20 && g.c < 0x7F)) { cv->setFont(); desenGl(g, x, base - 8, col, true); return; }
  base += g.dy;
  cv->setFont(FB);
  cv->drawChar(x, base, g.c, col, col, 1);
  cv->setFont();
  const GFXglyph &gg = FB->glyph[g.c - 0x20];
  int cx = x + gg.xOffset + gg.width / 2, top = base + gg.yOffset;
  if (g.mark == 1) {   // ă: caciula rotunda
    cv->drawPixel(cx - 3, top - 4, col); cv->drawPixel(cx + 3, top - 4, col);
    cv->drawPixel(cx - 3, top - 3, col); cv->drawPixel(cx + 3, top - 3, col);
    cv->drawFastHLine(cx - 2, top - 2, 5, col);
  } else if (g.mark == 2) {   // â, î: caciula ascutita; la î stergem intai punctul lui i
    if (g.c == 'i') {
      int xTop = base + FB->glyph['x' - 0x20].yOffset;
      for (int py = top; py < xTop - 1; py++)
        for (int px = x + gg.xOffset; px < x + gg.xOffset + gg.width; px++)
          if (px >= 0 && px < W && py >= 0 && py < H) cv->drawPixel(px, py, bgPx(px, py));
      top = xTop;
    }
    for (int k = 0; k < 2; k++) { cv->drawLine(cx - 3, top - 2 + k, cx, top - 5 + k, col); cv->drawLine(cx, top - 5 + k, cx + 3, top - 2 + k, col); }
  } else if (g.mark == 3) {   // ș, ț: virgula de sub
    cv->fillRect(cx - 1, base + 2, 2, 2, col);
    cv->drawPixel(cx - 1, base + 4, col);
    cv->drawPixel(cx - 2, base + 5, col);
  }
}

// rupe textul pe latimea `w` (pixeli); primul rand are partea de sus la yTop; intoarce numarul de randuri
int scrieMare(const char *s, int x, int yTop, int w, uint16_t col, int maxR, bool centrat, int pas) {
  decodeaza(s, false);
  int i = 0, rand = 0;
  while (i < nGl) {
    while (i < nGl && (gl[i].c == ' ' || gl[i].c == '\n')) i++;
    if (i >= nGl) break;
    int j = i, lat = 0, spatiu = -1, latSp = 0;
    while (j < nGl && gl[j].c != '\n') {
      int a = latMare(gl[j]);
      if (lat + a > w) break;
      if (gl[j].c == ' ') { spatiu = j; latSp = lat; }
      lat += a; j++;
    }
    int fin = j;
    if (j < nGl && gl[j].c != '\n' && gl[j].c != ' ' && spatiu > i) { fin = spatiu; lat = latSp; }
    if (fin == i) { fin = i + 1; lat = latMare(gl[i]); }
    if (rand < maxR && col) {
      int cx = x + (centrat ? (w - lat) / 2 : 0), base = yTop + 13 + rand * pas;
      for (int k = i; k < fin; k++) { desenMare(gl[k], cx, base, col); cx += latMare(gl[k]); }
    }
    rand++;
    i = fin;
  }
  return rand;
}

// ---------------- bucati comune ----------------
// bara de sus ca pe simulator: ora (gri), "lerna" (amber, rar), semnalul (gri = vorbeste cu serverul)
void baraStatus(bool cuOra) {
  cv->setFont(); cv->setTextSize(1); cv->cp437(true);
  if (cuOra) {
    tm t = acum();
    char s[8]; snprintf(s, sizeof(s), "%d:%02d", t.tm_hour, t.tm_min);
    for (int i = 0; s[i]; i++) { cv->drawChar(5 + i * 6, 2, s[i], GRI_STATUS, GRI_STATUS, 1); cv->drawChar(6 + i * 6, 2, s[i], GRI_STATUS, GRI_STATUS, 1); }
  }
  const char *b = "lerna";
  for (int i = 0; i < 5; i++) { cv->drawChar(61 + i * 8, 2, b[i], AMBER, AMBER, 1); cv->drawChar(62 + i * 8, 2, b[i], AMBER, AMBER, 1); }
  uint16_t c = wsOk ? GRI_STATUS : wifiOk ? AMBER : LINIE;
  for (int i = 0; i < 3; i++) cv->fillRoundRect(145 + i * 4, 9 - (3 + i * 2), 3, 3 + i * 2, 1, c);
  if (!wifiOk) cv->drawLine(144, 2, 156, 9, ROZ);
}

// ceasul cu alarma (in loc de emoji)
void clopotel(int cx, int cy, int r) {
  cv->fillCircle(cx - r + 1, cy - r + 1, r / 2, ROZ);
  cv->fillCircle(cx + r - 1, cy - r + 1, r / 2, ROZ);
  cv->fillCircle(cx, cy, r, ROZ);
  cv->fillCircle(cx, cy, r - 2, INK);
  cv->drawLine(cx, cy, cx, cy - r + 3, FUNDAL);
  cv->drawLine(cx, cy, cx + r - 3, cy, FUNDAL);
  cv->drawLine(cx - r + 2, cy + r, cx - r + 4, cy + r - 2, ROZ);
  cv->drawLine(cx + r - 2, cy + r, cx + r - 4, cy + r - 2, ROZ);
}
