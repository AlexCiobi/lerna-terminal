// Sah cu Lerna: joc contra lui Lerna (3 niveluri) si probleme de mat (verificate cu python-chess).
// Tabla 8x8 in stanga (patrate de 16 px), panoul lui Lerna in dreapta.
// Crucea muta cursorul (iese pe o margine, intra pe cealalta), A ia / pune piesa,
// B lasa piesa jos sau deschide meniul: continua, indiciu, ia inapoi, iesire.

enum { GOL, PION, CAL, NEBUN, TURN, DAMA, REGE };
int8_t Bd[64];            // 0 = sus (randul 8); alb pozitiv, negru negativ
int8_t sSide = 1;         // 1 alb la mutare, -1 negru
uint8_t sCast = 15;       // 1 alb mic, 2 alb mare, 4 negru mic, 8 negru mare
int8_t sEp = -1;
int8_t kPos[2];           // [0] alb, [1] negru
const int VAL[7] = {0, 100, 320, 330, 500, 900, 0};
const int8_t KN[8][2] = {{-2, -1}, {-2, 1}, {-1, -2}, {-1, 2}, {1, -2}, {1, 2}, {2, -1}, {2, 1}};
const int8_t KG[8][2] = {{-1, -1}, {-1, 0}, {-1, 1}, {0, -1}, {0, 1}, {1, -1}, {1, 0}, {1, 1}};
const int8_t DIRS[8][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}, {-1, -1}, {-1, 1}, {1, -1}, {1, 1}};

Mv mk(int f, int t, int pr, int fl) { Mv m; m.f = f; m.t = t; m.pr = pr; m.fl = fl; return m; }
inline bool inTabla(int r, int c) { return r >= 0 && r < 8 && c >= 0 && c < 8; }
inline int kIdx(int s) { return s == 1 ? 0 : 1; }

// ---------------- reguli ----------------
bool atacat(int sq, int by) {
  int r = sq >> 3, c = sq & 7;
  int pr = r + by;   // pionii albi (care urca) ataca din randul de dedesubt
  if (pr >= 0 && pr < 8) {
    if (c > 0 && Bd[pr * 8 + c - 1] == by * PION) return true;
    if (c < 7 && Bd[pr * 8 + c + 1] == by * PION) return true;
  }
  for (int k = 0; k < 8; k++) {
    int nr = r + KN[k][0], nc = c + KN[k][1];
    if (inTabla(nr, nc) && Bd[nr * 8 + nc] == by * CAL) return true;
    nr = r + KG[k][0]; nc = c + KG[k][1];
    if (inTabla(nr, nc) && Bd[nr * 8 + nc] == by * REGE) return true;
  }
  for (int d = 0; d < 8; d++) {
    int nr = r + DIRS[d][0], nc = c + DIRS[d][1];
    while (inTabla(nr, nc)) {
      int p = Bd[nr * 8 + nc];
      if (p) {
        if (p == by * DAMA || p == by * (d < 4 ? TURN : NEBUN)) return true;
        break;
      }
      nr += DIRS[d][0]; nc += DIRS[d][1];
    }
  }
  return false;
}

bool inSah() { return atacat(kPos[kIdx(sSide)], -sSide); }

int genMoves(Mv *L, bool cap) {
  int n = 0, s = sSide;
  for (int sq = 0; sq < 64; sq++) {
    int p = Bd[sq];
    if (p * s <= 0) continue;
    int t = abs(p), r = sq >> 3, c = sq & 7;
    if (t == PION) {
      int dr = -s, nr = r + dr;
      if (nr < 0 || nr > 7) continue;
      bool promo = nr == 0 || nr == 7;
      int fw = nr * 8 + c;
      if (Bd[fw] == 0 && (!cap || promo)) {
        L[n++] = mk(sq, fw, promo ? DAMA : 0, 0);
        if (!cap && r == (s == 1 ? 6 : 1) && Bd[fw + dr * 8] == 0) L[n++] = mk(sq, fw + dr * 8, 0, 4);
      }
      for (int dc = -1; dc <= 1; dc += 2) {
        int nc = c + dc;
        if (nc < 0 || nc > 7) continue;
        int to = nr * 8 + nc;
        if (Bd[to] * s < 0) L[n++] = mk(sq, to, promo ? DAMA : 0, 0);
        else if (to == sEp) L[n++] = mk(sq, to, 0, 1);
      }
    } else if (t == CAL || t == REGE) {
      for (int k = 0; k < 8; k++) {
        int nr = r + (t == CAL ? KN[k][0] : KG[k][0]), nc = c + (t == CAL ? KN[k][1] : KG[k][1]);
        if (!inTabla(nr, nc)) continue;
        int to = nr * 8 + nc;
        if (Bd[to] * s > 0 || (cap && Bd[to] == 0)) continue;
        L[n++] = mk(sq, to, 0, 0);
      }
    } else {
      int d0 = t == NEBUN ? 4 : 0, d1 = t == TURN ? 4 : 8;
      for (int d = d0; d < d1; d++) {
        int nr = r + DIRS[d][0], nc = c + DIRS[d][1];
        while (inTabla(nr, nc)) {
          int to = nr * 8 + nc;
          if (Bd[to] == 0) { if (!cap) L[n++] = mk(sq, to, 0, 0); }
          else { if (Bd[to] * s < 0) L[n++] = mk(sq, to, 0, 0); break; }
          nr += DIRS[d][0]; nc += DIRS[d][1];
        }
      }
    }
  }
  if (!cap) {
    if (s == 1) {
      if ((sCast & 1) && Bd[60] == REGE && Bd[63] == TURN && !Bd[61] && !Bd[62] && !atacat(60, -1) && !atacat(61, -1) && !atacat(62, -1)) L[n++] = mk(60, 62, 0, 2);
      if ((sCast & 2) && Bd[60] == REGE && Bd[56] == TURN && !Bd[57] && !Bd[58] && !Bd[59] && !atacat(60, -1) && !atacat(59, -1) && !atacat(58, -1)) L[n++] = mk(60, 58, 0, 2);
    } else {
      if ((sCast & 4) && Bd[4] == -REGE && Bd[7] == -TURN && !Bd[5] && !Bd[6] && !atacat(4, 1) && !atacat(5, 1) && !atacat(6, 1)) L[n++] = mk(4, 6, 0, 2);
      if ((sCast & 8) && Bd[4] == -REGE && Bd[0] == -TURN && !Bd[1] && !Bd[2] && !Bd[3] && !atacat(4, 1) && !atacat(3, 1) && !atacat(2, 1)) L[n++] = mk(4, 2, 0, 2);
    }
  }
  return n;
}

uint8_t masca(int sq) {
  switch (sq) {
    case 60: return 12; case 63: return 14; case 56: return 13;
    case 4: return 3; case 7: return 11; case 0: return 7;
  }
  return 15;
}

void faMutare(const Mv &m, Undo &u) {
  int s = sSide, p = Bd[m.f];
  u.cast = sCast; u.ep = sEp;
  u.capSq = (m.fl & 1) ? ((m.f & ~7) | (m.t & 7)) : m.t;
  u.cap = Bd[u.capSq];
  Bd[u.capSq] = 0;
  Bd[m.t] = m.pr ? m.pr * s : p;
  Bd[m.f] = 0;
  if (m.fl & 2) {
    if (m.t == 62) { Bd[61] = Bd[63]; Bd[63] = 0; }
    else if (m.t == 58) { Bd[59] = Bd[56]; Bd[56] = 0; }
    else if (m.t == 6) { Bd[5] = Bd[7]; Bd[7] = 0; }
    else if (m.t == 2) { Bd[3] = Bd[0]; Bd[0] = 0; }
  }
  if (abs(p) == REGE) kPos[kIdx(s)] = m.t;
  sEp = (m.fl & 4) ? (m.f + m.t) / 2 : -1;
  sCast &= masca(m.f) & masca(m.t);
  sSide = -s;
}

void desfaMutare(const Mv &m, const Undo &u) {
  sSide = -sSide;
  int s = sSide;
  int p = m.pr ? PION * s : Bd[m.t];
  Bd[m.t] = 0;
  Bd[m.f] = p;
  Bd[u.capSq] = u.cap;
  if (m.fl & 2) {
    if (m.t == 62) { Bd[63] = Bd[61]; Bd[61] = 0; }
    else if (m.t == 58) { Bd[56] = Bd[59]; Bd[59] = 0; }
    else if (m.t == 6) { Bd[7] = Bd[5]; Bd[5] = 0; }
    else if (m.t == 2) { Bd[0] = Bd[3]; Bd[3] = 0; }
  }
  if (abs(p) == REGE) kPos[kIdx(s)] = m.f;
  sCast = u.cast; sEp = u.ep;
}

// mutarea m e legala daca regele celui care muta nu ramane in sah
bool legala(const Mv &m) {
  Undo u; int mutator = sSide;
  faMutare(m, u);
  bool ok = !atacat(kPos[kIdx(mutator)], sSide);
  desfaMutare(m, u);
  return ok;
}
int genLegale(Mv *L) {
  int n = genMoves(L, false), k = 0;
  for (int i = 0; i < n; i++) if (legala(L[i])) L[k++] = L[i];
  return k;
}

void incarcaFen(const char *f) {
  memset(Bd, 0, sizeof(Bd));
  int sq = 0;
  const char *pc = "pnbrqk";
  for (; *f && *f != ' '; f++) {
    if (*f == '/') continue;
    if (*f >= '1' && *f <= '8') { sq += *f - '0'; continue; }
    const char *q = strchr(pc, tolower(*f));
    int t = q ? (q - pc) + 1 : 0;
    Bd[sq] = isupper(*f) ? t : -t;
    if (t == REGE) kPos[isupper(*f) ? 0 : 1] = sq;
    sq++;
  }
  f++;
  sSide = *f == 'b' ? -1 : 1;
  f += 2;
  sCast = 0;
  for (; *f && *f != ' '; f++) {
    if (*f == 'K') sCast |= 1; if (*f == 'Q') sCast |= 2;
    if (*f == 'k') sCast |= 4; if (*f == 'q') sCast |= 8;
  }
  sEp = -1;
}

// ---------------- Lerna gandeste ----------------
int evalueaza() {
  int sc = 0;
  for (int sq = 0; sq < 64; sq++) {
    int p = Bd[sq];
    if (!p) continue;
    int s = p > 0 ? 1 : -1, t = abs(p), r = sq >> 3, c = sq & 7;
    int rr = s == 1 ? 7 - r : r;                          // randul vazut din partea lui
    int cd = (abs(2 * r - 7) + abs(2 * c - 7)) / 2;       // cat de departe de centru (1..7)
    int b = 0;
    switch (t) {
      case PION: b = rr * 6 + ((c == 3 || c == 4) && rr >= 2 ? 10 : 0); break;
      case CAL: b = -(cd - 1) * 7; break;
      case NEBUN: b = -(cd - 1) * 3; break;
      case TURN: b = rr == 6 ? 15 : 0; break;
      case DAMA: b = -(cd - 1) * 2; break;
      case REGE: b = rr == 0 ? ((c <= 2 || c >= 6) ? 20 : 5) : -12 * rr; break;
    }
    sc += s * (VAL[t] + b);
  }
  return sc;
}

const int MAXP = 24;
Mv pool[MAXP][220];
int16_t pScor[MAXP][220];
uint32_t noduri;
bool cuQ = true;

void ordoneaza(Mv *L, int16_t *S, int n) {
  for (int i = 0; i < n; i++) {
    int v = abs(Bd[L[i].t]);
    if (L[i].fl & 1) v = PION;
    S[i] = (v ? 1000 + VAL[v] - VAL[abs(Bd[L[i].f])] / 10 : 0) + (L[i].pr ? 900 : 0);
  }
  for (int i = 1; i < n; i++) {
    Mv m = L[i]; int16_t s = S[i]; int j = i - 1;
    while (j >= 0 && S[j] < s) { L[j + 1] = L[j]; S[j + 1] = S[j]; j--; }
    L[j + 1] = m; S[j + 1] = s;
  }
}

int quiesce(int a, int b, int ply) {
  noduri++;
  int st = evalueaza() * sSide;
  if (st >= b || ply >= MAXP - 1) return st;
  if (st > a) a = st;
  Mv *L = pool[ply];
  int n = genMoves(L, true);
  ordoneaza(L, pScor[ply], n);
  for (int i = 0; i < n; i++) {
    Undo u; int mut = sSide;
    faMutare(L[i], u);
    if (atacat(kPos[kIdx(mut)], sSide)) { desfaMutare(L[i], u); continue; }
    int v = -quiesce(-b, -a, ply + 1);
    desfaMutare(L[i], u);
    if (v >= b) return v;
    if (v > a) a = v;
  }
  return a;
}

int negamax(int d, int a, int b, int ply) {
  if (d == 0) return cuQ ? quiesce(a, b, ply) : evalueaza() * sSide;
  if ((++noduri & 1023) == 0) yield();
  Mv *L = pool[ply];
  int n = genMoves(L, false);
  ordoneaza(L, pScor[ply], n);
  int legale = 0, best = -32000;
  for (int i = 0; i < n; i++) {
    Undo u; int mut = sSide;
    faMutare(L[i], u);
    if (atacat(kPos[kIdx(mut)], sSide)) { desfaMutare(L[i], u); continue; }
    legale++;
    int v = -negamax(d - 1, -b, -a, ply + 1);
    desfaMutare(L[i], u);
    if (v > best) best = v;
    if (v > a) a = v;
    if (a >= b) break;
  }
  if (!legale) return inSah() ? -30000 + ply : 0;
  return best;
}

// cea mai buna mutare pentru cine e la mutare; zgomot > 0 = greseste uneori (nivelul usor)
Mv cauta(int d, int zgomot) {
  Mv *L = pool[0];
  int n = genMoves(L, false);
  ordoneaza(L, pScor[0], n);
  Mv bm = mk(-1, -1, 0, 0);
  int best = -32001;
  noduri = 0;
  for (int i = 0; i < n; i++) {
    Undo u; int mut = sSide;
    faMutare(L[i], u);
    if (atacat(kPos[kIdx(mut)], sSide)) { desfaMutare(L[i], u); continue; }
    int v = zgomot ? -negamax(d - 1, -32000, 32000, 1) + random(-zgomot, zgomot + 1)
                   : -negamax(d - 1, -32000, -best + 1, 1);
    desfaMutare(L[i], u);
    if (v > best || (v == best && !zgomot && random(3) == 0)) { best = v; bm = L[i]; }
  }
  return bm;
}

// ---------------- probleme ----------------
const Problema PROBLEME[] = {
  {"k7/7R/8/8/8/8/8/6RK w - - 0 1", 1, "Scara cu turnurile", "Un turn inchide randul 7, celalalt da mat pe 8."},
  {"6k1/5ppp/8/8/8/8/5PPP/3R2K1 w - - 0 1", 1, "Mat pe ultimul rand", "Pionii lui ii blocheaza regele. Turnul intra pe randul 8."},
  {"7k/8/6K1/8/8/8/8/1Q6 w - - 0 1", 1, "Dama si regele", "Regele tau apara campurile, dama da mat de departe."},
  {"r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4", 1, "Matul ciobanului", "f7 e aparat doar de rege. Dama si nebunul lovesc acolo."},
  {"6rk/6pp/8/6N1/8/8/8/6K1 w - - 0 1", 1, "Mat inabusit", "Regele e inconjurat de piesele lui. Calul sare peste ele."},
  {"6k1/5p1p/6pB/8/8/8/5PPP/2Q3K1 w - - 0 1", 1, "Dama pe ultimul rand", "Nebunul pazeste g7, dama intra pe randul 8."},
  {"7k/8/8/8/8/8/R7/1R4K1 w - - 0 1", 2, "Scara in doua mutari", "Intai inchizi un rand, apoi dai mat pe celalalt."},
  {"k7/8/2K5/8/8/8/8/7Q w - - 0 1", 2, "Dama impinge regele", "O mutare linistita ii ia ultimul camp liber."},
  {"4r2k/6pp/7N/3Q4/8/8/8/6K1 w - - 0 1", 2, "Mostenirea lui Philidor", "Sacrifici dama pe g8, turnul o ia, calul da mat inabusit."},
};
const int NPB = sizeof(PROBLEME) / sizeof(PROBLEME[0]);

// ---------------- desen ----------------
// tabla in culorile Lerna: crem si maro deschis, ultima mutare si selectia in portocaliu
const uint16_t P_DESC = 0xEF5B, P_INCH = 0xC551;
const uint16_t U_DESC = 0xFE94, U_INCH = 0xE50D;
const uint16_t SELECT = AMBER, PIESA_NEAGRA = 0x2124, MARGINE_ALBA = 0x0841, MARGINE_NEAGRA = 0xEF5B;

const char *SPRITE[7][12] = {
  {},
  {"............", ".....##.....", "....####....", "....####....", ".....##.....", "....####....", ".....##.....", ".....##.....", "....####....", "...######...", "..########..", "............"},
  {"............", "....##.#....", "...######...", "..###.####..", ".#########..", ".####.####..", "......####..", ".....#####..", "....#####...", "....######..", "...########.", "............"},
  {"............", ".....##.....", "....####....", "...##.###...", "...#.####...", "...######...", "....####....", ".....##.....", "....####....", "...######...", "..########..", "............"},
  {"............", "..##.##.##..", "..########..", "...######...", "...######...", "...######...", "...######...", "...######...", "..########..", ".##########.", ".##########.", "............"},
  {"............", ".#...##...#.", ".##..##..##.", ".##.####.##.", "..########..", "..########..", "...######...", "...######...", "....####....", "...######...", "..########..", "............"},
  {"............", ".....##.....", "....####....", ".....##.....", "..##.##.##..", ".##########.", ".##########.", "..########..", "...######...", "...######...", "..########..", "............"},
};

void desenPiesa(int x, int y, int p) {
  int t = abs(p);
  uint16_t fill = p > 0 ? ALB : PIESA_NEAGRA, edge = p > 0 ? MARGINE_ALBA : MARGINE_NEAGRA;
  for (int r = 0; r < 12; r++)
    for (int c = 0; c < 12; c++)
      if (SPRITE[t][r][c] == '#') {
        cv->drawPixel(x + c - 1, y + r, edge); cv->drawPixel(x + c + 1, y + r, edge);
        cv->drawPixel(x + c, y + r - 1, edge); cv->drawPixel(x + c, y + r + 1, edge);
      }
  for (int r = 0; r < 12; r++)
    for (int c = 0; c < 12; c++)
      if (SPRITE[t][r][c] == '#') cv->drawPixel(x + c, y + r, fill);
}

// ---------------- jocul ----------------
enum { SF_START, SF_JOC, SF_PAUZA, SF_GATA, SF_INTRO };
int sFaza, sAleg, curR, curC, sel = -1, ultimF = -1, ultimT = -1, indF = -1, indT = -1;
int nivelSah = 2, pbIdx, pbMutari, pauzaAleg;
bool modPb, gandeste;
Mv leg[220]; int nLeg;
Mv ist[300]; Undo istU[300]; int nIst;
char mutLerna[8] = "", mesaj[16] = "", gataTitlu[24] = "", gataSub[64] = "";
uint16_t mesajCul;
int ochiLerna;   // 0 normal, 1 fericit, 2 trist, 3 gandeste

void notatie(const Mv &m, char *out) {
  const char LIT[7] = {0, 0, 'C', 'N', 'T', 'D', 'R'};
  int t = abs(Bd[m.f]);
  bool captura = Bd[m.t] != 0 || (m.fl & 1);
  int k = 0;
  if (m.fl & 2) { strcpy(out, (m.t & 7) == 6 ? "0-0" : "0-0-0"); k = strlen(out); }
  else {
    if (t != PION) out[k++] = LIT[t];
    else if (captura) out[k++] = 'a' + (m.f & 7);
    if (captura) out[k++] = 'x';
    out[k++] = 'a' + (m.t & 7);
    out[k++] = '0' + 8 - (m.t >> 3);
    if (m.pr) out[k++] = 'D';
  }
  out[k] = 0;
}

void joacaMutare(const Mv &m) {
  if (nIst < 300) { ist[nIst] = m; faMutare(m, istU[nIst]); nIst++; }
  else { Undo u; faMutare(m, u); }
  ultimF = m.f; ultimT = m.t; indF = indT = -1;
}

// verifica sfarsitul; intoarce true daca s-a terminat
bool verificaFinal() {
  nLeg = genLegale(leg);
  bool doarRegi = true;
  for (int i = 0; i < 64; i++) if (Bd[i] && abs(Bd[i]) != REGE) doarRegi = false;
  if (nLeg && !doarRegi) {
    if (inSah()) { strcpy(mesaj, "SAH!"); mesajCul = ROSU; } else mesaj[0] = 0;
    return false;
  }
  sFaza = SF_GATA; sAleg = 0;
  if (doarRegi || !inSah()) {
    strcpy(gataTitlu, "Remiza"); strcpy(gataSub, doarRegi ? "Au ramas doar regii." : "Pat: nu mai are mutari, dar nu e in sah.");
    ochiLerna = 0;
  } else if (sSide == -1) {   // negrul (Lerna sau aparatorul) e mat
    if (modPb) {
      int rez = mem.getInt("sahpb", 0);
      if (pbIdx + 1 > rez) mem.putInt("sahpb", pbIdx + 1);
      strcpy(gataTitlu, "Rezolvat!"); strncpy(gataSub, PROBLEME[pbIdx].idee, 63);
    } else {
      strcpy(gataTitlu, "Mat! Ai castigat"); strcpy(gataSub, nivelSah < 3 ? "Incearca un nivel mai greu." : "L-ai batut pe Lerna la greu!");
    }
    ochiLerna = modPb ? 1 : 2;
  } else {
    strcpy(gataTitlu, "Mat. A castigat Lerna"); strcpy(gataSub, "B, apoi Indiciu, te ajuta data viitoare.");
    ochiLerna = 1;
  }
  strcpy(mesaj, "MAT"); mesajCul = ROSU;
  return true;
}

void ochiMici(int x, int y) {
  for (int i = 0; i < 2; i++) {
    int cx = x + i * 11;
    if (ochiLerna == 1) { cv->fillRoundRect(cx, y + 2, 8, 8, 4, INK); cv->fillRoundRect(cx - 1, y + 6, 10, 8, 4, bgPx(cx, y + 6)); }
    else if (ochiLerna == 2) cv->fillRoundRect(cx, y + 6, 8, 4, 2, INK);
    else if (ochiLerna == 3) cv->fillRoundRect(cx + 2, y - 1, 7, 11, 3, INK);
    else cv->fillRoundRect(cx, y, 8, 13, 4, INK);
  }
}

void desenTabla() {
  for (int sq = 0; sq < 64; sq++) {
    int r = sq >> 3, c = sq & 7, x = c * 16, y = r * 16;
    bool desc = (r + c) % 2 == 0;
    uint16_t col = desc ? P_DESC : P_INCH;
    if (sq == ultimF || sq == ultimT) col = desc ? U_DESC : U_INCH;
    if (sq == indF || sq == indT) col = MINT;
    if (sq == sel) col = SELECT;
    if (Bd[sq] && abs(Bd[sq]) == REGE && (Bd[sq] > 0 ? 1 : -1) == sSide && inSah()) col = ROSU;
    cv->fillRect(x, y, 16, 16, col);
    if (Bd[sq]) desenPiesa(x + 2, y + 2, Bd[sq]);
  }
  if (sel >= 0)
    for (int i = 0; i < nLeg; i++)
      if (leg[i].f == sel) {
        int x = (leg[i].t & 7) * 16, y = (leg[i].t >> 3) * 16;
        if (Bd[leg[i].t]) cv->drawRoundRect(x + 1, y + 1, 14, 14, 3, SELECT);
        else cv->fillCircle(x + 8, y + 8, 2, 0x31A6);
      }
  if (sFaza == SF_JOC && !gandeste) {
    cv->drawRect(curC * 16, curR * 16, 16, 16, ROSU_BTN);
    cv->drawRect(curC * 16 + 1, curR * 16 + 1, 14, 14, ROSU_BTN);
  }
}

void desenPanou() {
  fundalZona(128, 0, 32, 128);
  ochiMici(134, 4);
  char s[12];
  if (modPb) {
    snprintf(s, sizeof(s), "%d/%d", pbIdx + 1, NPB); cvText(s, 129, 24, GRI);
    snprintf(s, sizeof(s), "mat %d", PROBLEME[pbIdx].n); cvText(s, 129, 36, AMBER);
  } else {
    const char *NV[] = {"", "usor", "mediu", "greu"};
    cvText(NV[nivelSah], 129, 24, GRI);
    cvText("Lerna", 129, 40, GRI_HINT);
    cvText(mutLerna, 129, 50, INK);
  }
  if (gandeste) cvText("...", 136, 68, LERNA, 2);
  else if (sFaza == SF_JOC) cvText("tu", 137, 72, VERDE);
  if (mesaj[0]) cvText(mesaj, 129, 90, mesajCul);
  cvText("B =", 129, 106, GRI_HINT); cvText("meniu", 129, 116, GRI_HINT);
}

void cutie(int y, int h) {
  cv->fillRoundRect(6, y, 116, h, 6, 0x10A2);
  cv->drawRoundRect(6, y, 116, h, 6, AMBER);
}

void desenSah() {
  if (sFaza == SF_START) {
    fundal();
    for (int i = 0; i < 8; i++) cv->fillRect(i * 20, 0, 20, 4, i % 2 ? P_INCH : P_DESC);
    cvText("Sah cu", 44, 12, INK, 2); cvText("Lerna", 50, 30, LERNA, 2);
    const char *NV[] = {"", "usor", "mediu", "greu"};
    char s[32];
    for (int i = 0; i < 2; i++) {
      int y = 54 + i * 28;
      bool a = i == sAleg;
      cv->fillRoundRect(10, y, 140, 24, 5, a ? LERNA : INEL);
      uint16_t tc = a ? PE_PORT : INK;
      if (i == 0) { cvText("Joc cu Lerna", 18, y + 4, tc); snprintf(s, sizeof(s), "< nivel %s >", NV[nivelSah]); cvText(s, 18, y + 14, a ? PE_PORT : GRI); }
      else { cvText("Probleme de mat", 18, y + 4, tc); snprintf(s, sizeof(s), "rezolvate %d din %d", mem.getInt("sahpb", 0), NPB); cvText(s, 18, y + 14, a ? PE_PORT : GRI); }
    }
    cvCentrat("A = start   B = inapoi", 116, GRI);
    trimite(0, 0, W, H);
    return;
  }
  desenTabla();
  desenPanou();
  if (sFaza == SF_INTRO) {
    const Problema &p = PROBLEME[pbIdx];
    cutie(26, 76);
    cvText(p.titlu, 12, 32, AMBER);
    char s[32]; snprintf(s, sizeof(s), "Albul da mat in %d", p.n);
    cvText(s, 12, 48, INK);
    cvText(p.n == 1 ? "(o singura mutare)" : "(Lerna se apara)", 12, 60, GRI);
    cvText("A = incep", 12, 86, LERNA);
  } else if (sFaza == SF_PAUZA) {
    const char *OPT[] = {"Continua", "Indiciu", modPb ? "Reia problema" : "Ia inapoi", "Iesire"};
    cutie(18, 92);
    for (int i = 0; i < 4; i++) {
      int y = 26 + i * 20;
      if (i == pauzaAleg) cv->fillRoundRect(12, y - 3, 104, 15, 3, LERNA);
      cvText(OPT[i], 20, y, i == pauzaAleg ? PE_PORT : INK);
    }
  } else if (sFaza == SF_GATA) {
    cutie(22, 86);
    cvText(gataTitlu, 12, 28, strstr(gataTitlu, "Lerna") ? ROSU : VERDE);
    cvRupt(gataSub, 12, 44, 17, INK);
    cvText(modPb && strstr(gataTitlu, "Rez") ? "A = urmatoarea" : "A = din nou", 12, 96, LERNA);
  }
  trimite(0, 0, W, H);
}

void incepePartida() {
  modPb = false; nIst = 0;
  incarcaFen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
  curR = 6; curC = 4; sel = -1; ultimF = ultimT = indF = indT = -1;
  mutLerna[0] = 0; mesaj[0] = 0; ochiLerna = 0; gandeste = false;
  verificaFinal();
  sFaza = SF_JOC;
}

void incepeProblema(int i) {
  modPb = true; pbIdx = i % NPB; nIst = 0; pbMutari = 0;
  incarcaFen(PROBLEME[pbIdx].fen);
  curR = 6; curC = 4; sel = -1; ultimF = ultimT = indF = indT = -1;
  mesaj[0] = 0; ochiLerna = 0; gandeste = false;
  verificaFinal();
  sFaza = SF_INTRO;
}

void incepeSah() { stare = SAH; sFaza = SF_START; sAleg = 0; nivelSah = mem.getInt("sahniv", 2); desenSah(); }

// Lerna muta (in partida) sau se apara (in problema)
void mutaLerna() {
  gandeste = true; ochiLerna = 3; desenSah();
  uint32_t t0 = millis();
  Mv m;
  if (modPb) { cuQ = true; m = cauta(3, 0); }
  else if (nivelSah == 1) { cuQ = false; m = cauta(1, 90); }
  else if (nivelSah == 2) { cuQ = true; m = cauta(3, 0); }
  else { cuQ = true; m = cauta(4, 0); }
  while (millis() - t0 < 600) delay(10);
  Serial.printf("sah: %lu noduri in %lu ms\n", (unsigned long)noduri, (unsigned long)(millis() - t0));
  bool captura = Bd[m.t] != 0;
  notatie(m, mutLerna);
  joacaMutare(m);
  gandeste = false;
  ochiLerna = captura ? 1 : 0;
  if (!verificaFinal() && inSah()) strcat(mutLerna, "+");
}

void dupaMutareaTa() {
  sel = -1;
  if (verificaFinal()) { desenSah(); return; }
  if (modPb) {
    pbMutari++;
    if (pbMutari >= PROBLEME[pbIdx].n) {
      sFaza = SF_GATA; strcpy(gataTitlu, "Nu e mat inca"); strcpy(gataSub, "Cauta o mutare cu sah care nu lasa scapare."); ochiLerna = 0;
      desenSah(); return;
    }
  }
  desenSah();
  mutaLerna();
  desenSah();
}

void indiciu() {
  gandeste = true; ochiLerna = 3; desenSah();
  cuQ = true;
  Mv m = cauta(modPb ? 2 * PROBLEME[pbIdx].n : 4, 0);   // matul se vede doar daca ajunge pana la randul celui matat
  gandeste = false; ochiLerna = 1;
  indF = m.f; indT = m.t;
  curR = m.f >> 3; curC = m.f & 7;
  strcpy(mesaj, "vezi"); mesajCul = LERNA;
}

void iaInapoi() {
  int k = (nIst >= 2) ? 2 : nIst;
  for (int i = 0; i < k; i++) { nIst--; desfaMutare(ist[nIst], istU[nIst]); }
  ultimF = nIst ? ist[nIst - 1].f : -1; ultimT = nIst ? ist[nIst - 1].t : -1;
  indF = indT = -1; mutLerna[0] = 0; ochiLerna = 0;
  verificaFinal();
}

void loopSah() {
  if (sFaza == SF_START) {
    if (apasat[BB]) { laMeniu(); return; }
    bool d = false;
    if (apasat[SUS] || apasat[JOS]) { sAleg ^= 1; d = true; }
    if (sAleg == 0 && apasat[ST] && nivelSah > 1) { nivelSah--; d = true; }
    if (sAleg == 0 && apasat[DR] && nivelSah < 3) { nivelSah++; d = true; }
    if (apasat[BA]) {
      mem.putInt("sahniv", nivelSah);
      if (sAleg == 0) incepePartida(); else incepeProblema(min((int)mem.getInt("sahpb", 0), NPB - 1));
      d = true;
    }
    if (d) desenSah();
    return;
  }
  if (sFaza == SF_INTRO) {
    if (apasat[BA]) { sFaza = SF_JOC; desenSah(); }
    if (apasat[BB]) { sFaza = SF_START; desenSah(); }
    return;
  }
  if (sFaza == SF_GATA) {
    if (apasat[BA]) {
      if (modPb) incepeProblema(strstr(gataTitlu, "Rez") ? pbIdx + 1 : pbIdx);
      else incepePartida();
      desenSah();
    }
    if (apasat[BB]) { sFaza = SF_START; desenSah(); }
    return;
  }
  if (sFaza == SF_PAUZA) {
    bool d = false;
    if (apasat[JOS]) { pauzaAleg = (pauzaAleg + 1) % 4; d = true; }
    if (apasat[SUS]) { pauzaAleg = (pauzaAleg + 3) % 4; d = true; }
    if (apasat[BB]) { sFaza = SF_JOC; d = true; }
    if (apasat[BA]) {
      sFaza = SF_JOC;
      if (pauzaAleg == 1) indiciu();
      else if (pauzaAleg == 2) { if (modPb) { incepeProblema(pbIdx); sFaza = SF_JOC; } else iaInapoi(); }
      else if (pauzaAleg == 3) { sFaza = SF_START; }
      d = true;
    }
    if (d) desenSah();
    return;
  }
  // SF_JOC, e randul tau
  bool d = false;
  if (apasat[SUS]) { curR = (curR + 7) % 8; d = true; }
  if (apasat[JOS]) { curR = (curR + 1) % 8; d = true; }
  if (apasat[ST]) { curC = (curC + 7) % 8; d = true; }
  if (apasat[DR]) { curC = (curC + 1) % 8; d = true; }
  if (apasat[BB]) {
    if (sel >= 0) sel = -1; else { sFaza = SF_PAUZA; pauzaAleg = 0; }
    d = true;
  }
  if (apasat[BA]) {
    int cur = curR * 8 + curC;
    d = true;
    if (sel >= 0 && cur != sel) {
      for (int i = 0; i < nLeg; i++)
        if (leg[i].f == sel && leg[i].t == cur) { joacaMutare(leg[i]); dupaMutareaTa(); return; }
    }
    if (cur == sel) sel = -1;
    else if (Bd[cur] * sSide > 0) {
      sel = -1;
      for (int i = 0; i < nLeg; i++) if (leg[i].f == cur) { sel = cur; break; }
      if (sel < 0) { strcpy(mesaj, "blocat"); mesajCul = GRI; }
    }
  }
  if (d) desenSah();
}

// ---------------- teste pe Serial ----------------
uint32_t perft(int d, int ply) {
  if (d == 0) return 1;
  Mv *L = pool[ply];
  int n = genMoves(L, false);
  uint32_t s = 0;
  for (int i = 0; i < n; i++) {
    Undo u; int mut = sSide;
    faMutare(L[i], u);
    if (!atacat(kPos[kIdx(mut)], sSide)) s += perft(d - 1, ply + 1);
    desfaMutare(L[i], u);
  }
  return s;
}

// "P": numara mutarile legale si le compara cu valorile cunoscute (start: 20, 400, 8902, 197281; Kiwipete: 48, 2039, 97862)
void testPerft() {
  struct { const char *fen; int d; uint32_t asteptat; } T[] = {
    {"rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", 4, 197281},
    {"r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862},
    {"8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 4, 43238},
  };
  for (auto &t : T) {
    incarcaFen(t.fen);
    uint32_t t0 = millis(), r = perft(t.d, 0);
    Serial.printf("perft %d: %lu (asteptat %lu) %s, %lu ms\n", t.d, (unsigned long)r, (unsigned long)t.asteptat, r == t.asteptat ? "OK" : "GRESIT", (unsigned long)(millis() - t0));
  }
  if (stare == SAH) incepeSah();
}

// "S": cat gandeste Lerna din pozitia de start, pe fiecare nivel
void testViteza() {
  for (int nv = 1; nv <= 3; nv++) {
    incarcaFen("r1bqkb1r/pppp1ppp/2n2n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4");
    uint32_t t0 = millis();
    cuQ = nv > 1;
    Mv m = cauta(nv == 1 ? 1 : nv + 1, nv == 1 ? 90 : 0);
    char s[8]; notatie(m, s);
    Serial.printf("nivel %d: %s, %lu noduri, %lu ms\n", nv, s, (unsigned long)noduri, (unsigned long)(millis() - t0));
  }
  for (int i = 0; i < NPB; i++) {
    incarcaFen(PROBLEME[i].fen);
    cuQ = true;
    uint32_t t0 = millis();
    Mv m = cauta(2 * PROBLEME[i].n, 0);
    char s[8]; notatie(m, s);
    Serial.printf("problema %d: indiciu %s, %lu ms\n", i + 1, s, (unsigned long)(millis() - t0));
  }
  // o pozitie grea de mijloc de joc, pentru timpul maxim la nivelul greu
  incarcaFen("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1");
  uint32_t t0 = millis(); cuQ = true; Mv m = cauta(4, 0); char s2[8]; notatie(m, s2);
  Serial.printf("greu, pozitie complicata: %s, %lu noduri, %lu ms\n", s2, (unsigned long)noduri, (unsigned long)(millis() - t0));
  if (stare == SAH) incepeSah();
}
