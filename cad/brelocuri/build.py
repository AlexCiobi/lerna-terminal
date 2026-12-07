"""Brelocuri Lerna. Doua fisiere pentru Bambu (P2S), fiecare cu un pat de mostre + cate un pat plin pe tip:
  v1 (A, B, C): baza alba 2,0 mm, logo portocaliu 0,8 mm.
  v2 (D, E, F): putin alb (baza 1,4 mm, stransa pe logo), rama + logo portocaliu 1,2 mm, punctele intr-un
                singur strat de 0,2 mm; F = baza neagra, puncte albe (aproape fara alb).
Fiecare culoare sta in straturile ei, deci se schimba filamentul de 1-2 ori pe pat, nu pe fiecare strat.

    uv run --no-project --with manifold3d --with numpy --with matplotlib python build.py
"""
import json
import math
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import manifold3d as mf
import numpy as np

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
LOGO = HERE.parent.parent / "brand" / "logo-lerna-site.svg"
SETTINGS = HERE.parent / "bambu_p2s_settings.json"

BASE_H = 2.0        # alb, 10 straturi de 0,2
RELIEF_H = 0.8      # portocaliu, 4 straturi
HOLE_D = 4.6        # pentru inel de chei / lant / snur
PLATE = 256.0
EDGE = 7.0          # margine fata de marginea patului
GAP = 3.0           # intre brelocuri
TOWER = (0.0, 190.0, 70.0, 256.0)   # x0, y0, x1, y1: colt lasat liber pentru turnul de purjare (wipe_tower 15, 220)
WT = (15, 220)                       # pozitia turnului; H (poza) il coboara, are mai multe schimbari pe strat
WHITE, ORANGE, BLACK, RED = "#FFFFFF", "#E8682A", "#1E1E1E", "#C8202A"
COL = {1: WHITE, 2: ORANGE, 3: BLACK, 4: RED}
NUME = {1: "alb", 2: "portocaliu", 3: "negru", 4: "rosu"}
BASE2, TOP2, DOT_H, RIM = 1.4, 1.2, 0.2, 1.2   # v2


# ------------------------------------------------------------------ logo din SVG
def svg_polys():
    """Wordmark-ul 'lerna' (Arial Rounded Bold, din site) ca liste de puncte in unitatile fontului, y in sus."""
    d = re.search(r' d="([^"]+)"', LOGO.read_text()).group(1)
    toks = re.findall(r"[MVHQLZ]|-?\d+(?:\.\d+)?", d)
    polys, cur, i, cmd = [], [], 0, None
    x = y = 0.0
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t
            i += 1
            if cmd == "Z":
                polys.append(np.array(cur))
                cur = []
            continue
        if cmd == "M":
            x, y = float(toks[i]), float(toks[i + 1]); i += 2
            cur = [(x, -y)]
        elif cmd == "L":
            x, y = float(toks[i]), float(toks[i + 1]); i += 2
            cur.append((x, -y))
        elif cmd == "H":
            x = float(toks[i]); i += 1
            cur.append((x, -y))
        elif cmd == "V":
            y = float(toks[i]); i += 1
            cur.append((x, -y))
        elif cmd == "Q":
            cx, cy, ex, ey = map(float, toks[i:i + 4]); i += 4
            for s in np.linspace(0, 1, 9)[1:]:
                px = (1 - s) ** 2 * x + 2 * (1 - s) * s * cx + s * s * ex
                py = (1 - s) ** 2 * y + 2 * (1 - s) * s * cy + s * s * ey
                cur.append((px, -py))
            x, y = ex, ey
    return polys


def area(p):
    return 0.5 * float(np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]))


WORD = svg_polys()
OUTER_SIGN = np.sign(max((area(p) for p in WORD), key=abs))
W_X0, W_X1 = min(p[:, 0].min() for p in WORD), max(p[:, 0].max() for p in WORD)
W_Y0, W_Y1 = min(p[:, 1].min() for p in WORD), max(p[:, 1].max() for p in WORD)


def circle(cx, cy, r, n=64):
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    return np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], axis=1)


def xs(polys, rule=mf.FillRule.EvenOdd):
    return mf.CrossSection([p.astype(np.float64).tolist() for p in polys], rule)


def word(width, dots=False, dot_scale=1.0):
    """Logo-ul la latimea data (mm), coltul stanga-jos al cuvantului in (0, 0). Punctele = cele 3 de pe logo
    (aceleasi proportii ca brand/lerna_logo_800.png), deasupra literelor r-n."""
    s = width / (W_X1 - W_X0)
    polys = [np.stack([(p[:, 0] - W_X0) * s, (p[:, 1] - W_Y0) * s], axis=1) for p in WORD]
    sec = xs(polys)
    outer = xs([q for q, p in zip(polys, WORD) if np.sign(area(p)) == OUTER_SIGN], mf.FillRule.NonZero)
    if dots:
        cx = (W_X1 - W_X0) / 2 * s
        top = (W_Y1 - W_Y0) * s
        r = 124 * s * dot_scale
        cy = top + 839 * s
        dsec = xs([circle(cx + k * 406 * s, cy, r) for k in (-1, 0, 1)], mf.FillRule.Positive)
        sec, outer = sec + dsec, outer + dsec
    return sec, outer, s


def logo(width, dot_scale=1.15):
    """Literele si cele 3 puncte, separat (aceleasi coordonate)."""
    letters, _, sc = word(width)
    full, _, _ = word(width, dots=True, dot_scale=dot_scale)
    return letters, full - letters, sc


def close(sec, r=1.5):
    """Rotunjeste colturile intrate (unde gaura-urechiusa se lipeste de corp)."""
    return sec.offset(r, mf.JoinType.Round, 2.0, 48).offset(-r, mf.JoinType.Round, 2.0, 48)


def rrect(w, h, r, n=12):
    pts = []
    for cx, cy, a0 in ((w - r, r, -90), (w - r, h - r, 0), (r, h - r, 90), (r, r, 180)):
        for a in np.linspace(math.radians(a0), math.radians(a0 + 90), n):
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return xs([np.array(pts)], mf.FillRule.Positive)


# ------------------------------------------------------------------ cele 3 tipuri
def tip_eticheta():
    """A: placuta 56 x 28, gaura in stanga, logo cu puncte in dreapta."""
    w, h = 56.0, 28.0
    text, _, s = word(37.0, dots=True, dot_scale=1.15)
    tb = text.bounds()
    base = rrect(w, h, 6.0) - xs([circle(7.0, h / 2, HOLE_D / 2)])
    x0 = 13.5 + (w - 13.5 - 3.5 - (tb[2] - tb[0])) / 2
    text = text.translate((x0 - tb[0], (h - (tb[3] - tb[1])) / 2 - tb[1]))
    return base, text


def tip_contur():
    """B: taiat dupa forma literelor (2,2 mm alb in jur), inel in stanga. Cel mai putin filament."""
    text, outer, s = word(46.0)
    blob = outer.offset(2.2, mf.JoinType.Round, 2.0, 48)
    blob = xs([np.array(p) for p in blob.to_polygons() if area(np.array(p)) > 0], mf.FillRule.Positive)
    b = blob.bounds()
    ring_c = (b[0] - 2.6, 5.2)
    ring = xs([circle(*ring_c, 5.0)], mf.FillRule.Positive)
    neck = xs([np.array([(ring_c[0], 1.4), (b[0] + 4, 1.4), (b[0] + 4, 9.0), (ring_c[0], 9.0)])], mf.FillRule.Positive)
    base = (blob + ring + neck) - xs([circle(*ring_c, HOLE_D / 2)])
    return base, text


def tip_rotund():
    """C: insigna rotunda d 40, gaura sus, logo ca in poza de profil (puncte deasupra)."""
    d = 40.0
    text, _, s = word(30.0, dots=True, dot_scale=1.2)
    tb = text.bounds()
    hole_y = d - 5.6
    tab = xs([circle(d / 2, hole_y, 5.2)], mf.FillRule.Positive)
    base = (xs([circle(d / 2, d / 2, d / 2, 128)], mf.FillRule.Positive) + tab) - xs([circle(d / 2, hole_y, HOLE_D / 2)])
    text = text.translate((d / 2 - (tb[0] + tb[2]) / 2, d / 2 - 2.6 - (tb[1] + tb[3]) / 2))
    return base, text


def v1(fn):
    def parts():
        base, text = fn()
        assert (text - base).area() < 1e-3, "literele ies din baza"
        return [(base, 0.0, BASE_H, 1), (text, BASE_H, RELIEF_H, 2)]
    return parts


def v2(base, letters, dots, base_ext, dot_ext):
    """Baza (base_ext), deasupra: rama de 1,2 mm pe margine si in jurul gaurii + literele (portocaliu),
    punctele intr-un strat (dot_ext)."""
    rim = base - base.offset(-RIM, mf.JoinType.Round, 2.0, 48)
    orange = rim + letters
    assert (letters - base.offset(-RIM - 0.6)).area() < 1e-3, "literele ating rama"
    assert (dots - (dots - orange)).area() < 1e-3, "punctele se suprapun cu portocaliul"
    return [(base, 0.0, BASE2, base_ext), (orange, BASE2, TOP2, 2), (dots, BASE2, DOT_H, dot_ext)]


def eticheta_slim(base_ext, dot_ext):
    letters, dots, _ = logo(38.0)
    b = (letters + dots).bounds()
    pad, left = RIM + 1.5, RIM + 2.8          # mai mult loc in stanga: inelul gaurii sta departe de "l"
    w, h = b[2] - b[0] + pad + left, b[3] - b[1] + 2 * pad
    letters, dots = letters.translate((left - b[0], pad - b[1])), dots.translate((left - b[0], pad - b[1]))
    hc = (-3.0, h / 2 - 1.0)
    body = rrect(w, h, 4.0) + xs([circle(*hc, 4.7)], mf.FillRule.Positive)
    base = close(body) - xs([circle(*hc, HOLE_D / 2)])
    return v2(base, letters, dots, base_ext, dot_ext)


def tip_d():
    """D: eticheta mica, alb doar sub logo, rama portocalie, puncte negre."""
    return eticheta_slim(1, 3)


def tip_f():
    """F: ca D, dar baza neagra si puncte albe (ca ecranul lui Lerna)."""
    return eticheta_slim(3, 1)


def tip_e():
    """E: rotund d 35, gaura sus, rama portocalie, puncte negre."""
    d = 35.0
    letters, dots, _ = logo(26.0, 1.2)
    b = (letters + dots).bounds()
    off = (d / 2 - (b[0] + b[2]) / 2, d / 2 - 2.4 - (b[1] + b[3]) / 2)
    letters, dots = letters.translate(off), dots.translate(off)
    hy = d - 4.4
    base = xs([circle(d / 2, d / 2, d / 2, 128)], mf.FillRule.Positive) - xs([circle(d / 2, hy, HOLE_D / 2)])
    return v2(base, letters, dots, 1, 3)


def tip_g():
    """G: fata terminalului, scara ~1:3 (fata reala 180 x 91, vezi cad/params.py), urechiusa sus la mijloc.
    3 dec, dupa prima proba (IMG_8589): se printeaza CU FATA IN JOS pe placa texturata. Fata iese plata si curata,
    culorile stau in primele 2 straturi (0-0,4) cu alb in spatele lor, deci portocaliul si rosul nu mai trec prin negru.
    Desenul e oglindit (se citeste cand intorci brelocul). Gaurelele boxelor 1,5 mm (1,2 in relief n-au iesit)."""
    k = 0.32
    w, h = 58.0, 29.0
    cx, cy = w / 2, h / 2
    body = rrect(w, h, 3.6)
    hc = (cx, h + 1.6)
    tab = xs([circle(*hc, 4.4)], mf.FillRule.Positive)
    base = close(body + tab, 1.2) - xs([circle(*hc, HOLE_D / 2 - 0.3)])
    P = mf.FillRule.Positive
    # ecranul (rama 56 x 44 la u = 14), marit ca sa incapa un "lerna" mai gros
    sw, sh = 21.2, 15.6
    sy = cy + 14.0 * k
    screen = rrect(sw, sh, 1.6).translate((cx - sw / 2, sy - sh / 2))
    letters, _, _ = word(16.4)
    lb = letters.bounds()
    letters = letters.translate((cx - (lb[0] + lb[2]) / 2, sy - (lb[1] + lb[3]) / 2 + 0.3))
    # boxele: inel + gaurele negre pe alb (ca pe aparat)
    spk = []
    for sx in (-1, 1):
        c = (cx + sx * 19.6, cy)
        spk.append(xs([circle(*c, 7.0, 96)], P) - xs([circle(*c, 6.15, 96)], P))
        pitch, r = 2.45, 0.75
        for j in range(-3, 4):
            for i in range(-3, 4):
                x = c[0] + (i + (0.5 if j % 2 else 0.0)) * pitch
                y = c[1] + j * pitch * 0.866
                if math.hypot(x - c[0], y - c[1]) <= 4.6:
                    spk.append(xs([circle(x, y, r, 24)], P))
    dp = (cx - 17.0 * k, cy - 23.5 * k)
    dpad = [xs([circle(dp[0] + dx, dp[1] + dy, 1.15, 32)], P) for dx, dy in ((2.55, 0), (-2.55, 0), (0, 2.55), (0, -2.55))]
    bpos = (cx + 7.5 * k, cy - 27.0 * k)
    apos = (cx + 23.5 * k, cy - 19.0 * k)
    bbtn = xs([circle(*bpos, 2.0, 48)], P)
    red = xs([circle(*apos, 1.6, 48)], P)
    aring = xs([circle(*apos, 2.3, 48)], P) - red
    black = screen - letters
    for q in spk + dpad + [bbtn, aring]:
        black = black + q
    colored = black + letters + red
    assert (colored - base.offset(-1.0)).area() < 1e-3, "culorile ies din corp"
    assert (letters - screen.offset(-0.9)).area() < 1e-3, "literele ies din ecran"
    white_face = base - colored
    F = 0.4                              # 2 straturi de culoare pe fata
    parts = [(base, F, 1.6, 1), (white_face, 0.0, F, 1), (black, 0.0, F, 3), (letters, 0.0, F, 2), (red, 0.0, F, 4)]
    return [(sec.mirror((1.0, 0.0)), z0, hh, e) for sec, z0, hh, e in parts]


def tip_h():
    """H: "poza". Fata terminalului ca dreptunghi plat, cu o dunga neagra subtire pe margine; urechiusa cu gaura
    in afara dreptunghiului, sus la mijloc (ca la G). Totul plat: culorile stau in aceleasi ultime 3 straturi.
    Straturi: alb 0-1,6 | 1,6-2,2: alb, negru (dunga, ecran, boxe, butoane), "lerna" portocaliu pe ecran, A rosu."""
    k = 0.32
    w, h = 58.0, 29.0
    LINE, BASE, IMG = 0.9, 1.6, 0.6
    cx, cy = w / 2, h / 2
    body = rrect(w, h, 1.6)
    hc = (cx, h + 3.2)
    tab = xs([circle(*hc, 4.2)], mf.FillRule.Positive) + rrect(7.0, 4.0, 0.0).translate((cx - 3.5, h - 1.0))
    hole = xs([circle(*hc, HOLE_D / 2 - 0.3)])
    base = close(body + tab, 1.5) - hole
    blk = body - body.offset(-LINE)                       # dunga de pe margine
    sw, sh = 19.6, 15.0
    sy = cy + 14.0 * k
    screen = rrect(sw, sh, 1.6).translate((cx - sw / 2, sy - sh / 2))
    blk = blk + screen
    for sx in (-1, 1):
        c = (cx + sx * 60.3 * k, cy)
        blk = blk + (xs([circle(*c, 7.3, 96)], mf.FillRule.Positive) - xs([circle(*c, 6.5, 96)], mf.FillRule.Positive))
        pitch, r = 2.15, 0.6
        for j in range(-3, 4):
            for i in range(-3, 4):
                x = c[0] + (i + (0.5 if j % 2 else 0.0)) * pitch
                y = c[1] + j * pitch * 0.866
                if math.hypot(x - c[0], y - c[1]) <= 5.2:
                    blk = blk + xs([circle(x, y, r, 20)], mf.FillRule.Positive)
    dp = (cx - 17.0 * k, cy - 23.5 * k)
    for dx, dy in ((2.55, 0), (-2.55, 0), (0, 2.55), (0, -2.55)):
        blk = blk + xs([circle(dp[0] + dx, dp[1] + dy, 1.15, 32)], mf.FillRule.Positive)
    blk = blk + xs([circle(cx + 7.5 * k, cy - 27.0 * k, 2.0, 48)], mf.FillRule.Positive)
    apos = (cx + 23.5 * k, cy - 19.0 * k)
    aring = xs([circle(*apos, 2.2, 48)], mf.FillRule.Positive)
    red = xs([circle(*apos, 1.55, 48)], mf.FillRule.Positive)
    letters, _, _ = word(13.6)
    lb = letters.bounds()
    letters = letters.translate((cx - (lb[0] + lb[2]) / 2, sy - (lb[1] + lb[3]) / 2 + 0.3))
    blk = (blk + aring) - red - letters
    white = base - blk - red - letters
    assert (blk - body).area() < 1e-3 and (letters - screen.offset(-1.2)).area() < 1e-3
    tot = blk.area() + white.area() + letters.area() + red.area()
    assert abs(tot - base.area()) < 0.05, (tot, base.area())   # stratul de sus acopera tot, fara suprapuneri
    z = BASE
    return [(base, 0.0, BASE, 1), (white, z, IMG, 1), (blk, z, IMG, 3), (letters, z, IMG, 2), (red, z, IMG, 4)]


TIPURI = {
    "A": ("Eticheta", v1(tip_eticheta)),
    "B": ("Contur", v1(tip_contur)),
    "C": ("Rotund", v1(tip_rotund)),
    "D": ("Eticheta mica", tip_d),
    "E": ("Rotund mic", tip_e),
    "F": ("Eticheta neagra", tip_f),
    "G": ("Terminal", tip_g),
    "H": ("Poza", tip_h),
}


# ------------------------------------------------------------------ plase -> mesh
def extrude(sec, z0, h):
    m = mf.Manifold.extrude(sec, h).translate((0, 0, z0))
    g = m.to_mesh()
    v = np.array(g.vert_properties, dtype=np.float64)[:, :3]
    t = np.array(g.tri_verts, dtype=np.int64)
    return v, t


def open_edges(t):
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    _, c = np.unique(e, axis=0, return_counts=True)
    return int((c != 2).sum())


def piece(key, rot=False):
    parts = TIPURI[key][1]()
    if rot:
        parts = [(sec.rotate(90), z0, h, e) for sec, z0, h, e in parts]
    b = parts[0][0].bounds()
    out, vol = [], {}
    for sec, z0, h, e in parts:
        sec = sec.translate((-b[0], -b[1]))
        v, t = extrude(sec, z0, h)
        assert open_edges(t) == 0, key
        out.append(dict(sec=sec, z0=z0, h=h, ext=e, mesh=(v, t)))
        vol[e] = vol.get(e, 0.0) + sec.area() * h
    return dict(key=key, rot=rot, w=b[2] - b[0], h=b[3] - b[1], parts=out, vol=vol)


# ------------------------------------------------------------------ asezare pe pat
def free(x, y, w, h):
    x0, y0, x1, y1 = TOWER
    return x + w <= x0 or x >= x1 or y + h <= y0 or y >= y1


def fill(pieces_seq, limit=None):
    """Randuri de jos in sus, sare peste coltul turnului. pieces_seq: functie i -> piesa. -> [(piesa, x, y)]"""
    out, y, i = [], EDGE, 0
    while True:
        p = pieces_seq(i)
        if y + p["h"] > PLATE - EDGE:
            break
        x, row_h = EDGE, 0.0
        while True:
            p = pieces_seq(i)
            if x + p["w"] > PLATE - EDGE or (limit and len(out) >= limit):
                break
            if free(x, y, p["w"], p["h"]):
                out.append((p, x, y)); i += 1
                row_h = max(row_h, p["h"])
            x += p["w"] + GAP
            if not free(x, y, 1, p["h"]) and x < TOWER[2]:
                x = TOWER[2] + GAP
        if limit and len(out) >= limit:
            break
        y += (row_h or p["h"]) + GAP
    return center(out)


def center(items):
    """Muta tot grupul spre mijlocul patului, cat se poate fara sa intre in coltul turnului."""
    x1 = max(x + p["w"] for p, x, y in items)
    y1 = max(y + p["h"] for p, x, y in items)
    x0 = min(x for p, x, y in items)
    y0 = min(y for p, x, y in items)
    dx = (PLATE - x1 - x0) / 2
    dy = (PLATE - y1 - y0) / 2
    for fx, fy in ((1, 1), (1, 0), (0, 1), (0.5, 0.5), (0, 0)):
        moved = [(p, x + dx * fx, y + dy * fy) for p, x, y in items]
        if all(free(x, y, p["w"], p["h"]) for p, x, y in moved):
            return moved
    return items


def mostre(pieces, n=2):
    """Cate n din fiecare tip, pe randuri, in mijlocul patului."""
    rows = list(pieces.values())
    total_h = sum(p["h"] for p in rows) + 8.0 * (len(rows) - 1)
    y = (PLATE - total_h) / 2
    out = []
    for p in rows:
        w = n * p["w"] + (n - 1) * 8.0
        x = (PLATE - w) / 2
        for k in range(n):
            out.append((p, x + k * (p["w"] + 8.0), y))
        y += p["h"] + 8.0
    assert all(free(x, y, p["w"], p["h"]) for p, x, y in out)
    return out


# ------------------------------------------------------------------ 3MF Bambu, obiecte din 2 parti
_NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
       'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
       'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')


def mesh_xml(oid, v, t):
    vx = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{d:.4f}"/>' for a, b, d in v)
    tx = "".join(f'<triangle v1="{a}" v2="{b}" v3="{d}"/>' for a, b, d in t)
    return f'<object id="{oid}" type="model"><mesh><vertices>{vx}</vertices><triangles>{tx}</triangles></mesh></object>'


def plate_origin(i, n):
    cols = math.ceil(math.sqrt(n))
    row, col = divmod(i, cols)
    s = PLATE * 1.2
    return col * s, -row * s


# presetarea lui de imprimanta (ventilatorul din dreapta P2 oprit, ca sa nu se dezlipeasca de pe pat)
MY_PRINTER = Path.home() / "Library/Application Support/BambuStudio/user/4060487504/machine" / \
    "Bambu Lab P2S 0.4 nozzle - Anti Warp Winter.json"


def project_settings():
    d = json.loads(SETTINGS.read_text())
    d["filament_colour"] = [WHITE, ORANGE, BLACK, RED]
    # 280 peste tot era prea putin din negru spre portocaliu/rosu/alb (portocaliu murdar pe proba din 3 dec)
    d["flush_volumes_matrix"] = [str(v) for v in (
        0, 260, 160, 260,
        520, 0, 180, 280,
        700, 600, 0, 500,
        600, 380, 160, 0)]
    d["elefant_foot_compensation"] = "0"   # altfel primul strat (fata) se strange si apar fante intre culori
    d["curr_bed_type"] = "Textured PEI Plate"
    d["wipe_tower_x"], d["wipe_tower_y"] = [str(WT[0])] * 4, [str(WT[1])] * 4
    if MY_PRINTER.exists():
        mp = json.loads(MY_PRINTER.read_text())
        keys = [k for k in ("machine_start_gcode", "layer_change_gcode", "machine_end_gcode") if k in mp]
        for k in keys:
            d[k] = mp[k]
        d["printer_settings_id"] = mp["name"]
        d["inherits_group"][-1] = mp["inherits"]
        d["different_settings_to_system"][-1] = ";".join(keys)
        # dupa fiecare schimbare de filament Bambu scrie "M106 P2 S255"; imediat dupa vine filament start gcode
        n = len(d["filament_colour"])
        fsg = d.get("filament_start_gcode") or ["; filament start gcode\n"]
        fsg = (fsg * n)[:n]
        d["filament_start_gcode"] = [g.rstrip("\n") + "\nM106 P2 S0 ; ventilatorul din dreapta ramane oprit (anti-warp)\n" for g in fsg]
        for i in range(1, 1 + n):
            if "filament_start_gcode" not in d["different_settings_to_system"][i]:
                d["different_settings_to_system"][i] = ";".join(x for x in (d["different_settings_to_system"][i], "filament_start_gcode") if x)
    return json.dumps(d, indent=4)


def write_3mf(path, plates, title):
    """plates: [(nume, [(piesa, x, y), ...])]. Fiecare breloc = un obiect cu 2 parti: baza (filament 1, alb)
    si logo (filament 2, portocaliu)."""
    files, res, build, cfg, rels, pl = {}, [], [], [], [], []
    oid, n, next_id = 0, len(plates), 1
    for pi, (pname, items) in enumerate(plates, start=1):
        ids = []
        for k, (p, x, y) in enumerate(items, start=1):
            oid += 1
            allv = np.vstack([q["mesh"][0] for q in p["parts"]])
            c = (allv.min(axis=0) + allv.max(axis=0)) / 2
            mids = [next_id + k for k in range(len(p["parts"]))]
            wid = next_id + len(p["parts"])
            next_id = wid + 1
            fn = f"3D/Objects/object_{oid}.model"
            files[fn] = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {_NS}>'
                         f'<metadata name="BambuStudio:3mfVersion">1</metadata><resources>'
                         + "".join(mesh_xml(m, q["mesh"][0] - c, q["mesh"][1]) for m, q in zip(mids, p["parts"]))
                         + '</resources><build/></model>')
            rels.append(f'<Relationship Target="/{fn}" Id="rel-{oid}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
            res.append(f'<object id="{wid}" type="model"><components>'
                       + "".join(f'<component p:path="/{fn}" objectid="{m}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>' for m in mids)
                       + '</components></object>')
            ox, oy = plate_origin(pi - 1, n)
            build.append(f'<item objectid="{wid}" transform="1 0 0 0 1 0 0 0 1 '
                         f'{ox + x + c[0]:.4f} {oy + y + c[1]:.4f} {c[2]:.4f}" printable="1"/>')
            name = f'{p["key"]} {TIPURI[p["key"]][0]} {k}'
            cfg.append(f'<object id="{wid}"><metadata key="name" value="{escape(name)}"/>'
                       f'<metadata key="extruder" value="{p["parts"][0]["ext"]}"/>'
                       + "".join(f'<part id="{m}" subtype="normal_part"><metadata key="name" value="{NUME[q["ext"]]} z{q["z0"]:.1f}"/>'
                                 f'<metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>'
                                 f'<metadata key="extruder" value="{q["ext"]}"/></part>' for m, q in zip(mids, p["parts"]))
                       + '</object>')
            ids.append(wid)
        inst = "".join(f'<model_instance><metadata key="object_id" value="{i}"/><metadata key="instance_id" value="0"/>'
                       f'<metadata key="identify_id" value="{1000 + i}"/></model_instance>' for i in ids)
        pl.append(f'<plate><metadata key="plater_id" value="{pi}"/><metadata key="plater_name" value="{escape(pname)}"/>'
                  f'<metadata key="locked" value="false"/>{inst}</plate>')
    model = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {_NS}>'
             '<metadata name="Application">BambuStudio-02.08.02.61</metadata>'
             '<metadata name="BambuStudio:3mfVersion">1</metadata>'
             f'<metadata name="Title">{escape(title)}</metadata>'
             f'<resources>{"".join(res)}</resources><build>{"".join(build)}</build></model>')
    config = '<?xml version="1.0" encoding="UTF-8"?>\n<config>' + "".join(cfg) + "".join(pl) + "</config>"
    rel_main = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    rel_model = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                 + "".join(rels) + "</Relationships>")
    ct = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
          '<Default Extension="png" ContentType="image/png"/>'
          '<Default Extension="config" ContentType="text/xml"/></Types>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rel_main)
        z.writestr("3D/3dmodel.model", model)
        z.writestr("3D/_rels/3dmodel.model.rels", rel_model)
        for fn, txt in files.items():
            z.writestr(fn, txt)
        z.writestr("Metadata/model_settings.config", config)
        z.writestr("Metadata/project_settings.config", project_settings())


# ------------------------------------------------------------------ poza de ansamblu
BG = "#565c66"


def grams(p):
    return {NUME[e]: round(v * 1.24 / 1000, 2) for e, v in sorted(p["vol"].items())}


def draw(plates, pieces, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon, Rectangle

    from matplotlib.path import Path as MPath
    from matplotlib.patches import PathPatch

    def paint(ax, p, x, y, lw=0.6, big=False):
        """Fiecare parte ca o singura forma cu goluri (golurile raman transparente)."""
        order = sorted(p["parts"], key=lambda q: -q["z0"]) if (p["key"] == "G" and big) else p["parts"]
        for z, q in enumerate(order):
            verts, codes = [], []
            for poly in q["sec"].to_polygons():
                a = np.array(poly)
                if p["key"] == "G" and big:
                    a[:, 0] = p["w"] - a[:, 0]       # fata in jos: in poza o aratam intoarsa
                a = a + (x, y)
                verts += a.tolist() + [a[0].tolist()]
                codes += [MPath.MOVETO] + [MPath.LINETO] * (len(a) - 1) + [MPath.CLOSEPOLY]
            fc = COL[q["ext"]]
            ax.add_patch(PathPatch(MPath(verts, codes), fc=fc, ec="#9a9a9a" if z == 0 else fc, lw=lw, zorder=2 + z))

    n = len(pieces)
    fig = plt.figure(figsize=(4.4 * max(n, len(plates)), 10), facecolor=BG)
    for j, p in enumerate(pieces.values()):
        ax = fig.add_axes([0.01 + j / n, 0.50, 0.98 / n, 0.44])
        ax.set_facecolor(BG); ax.set_aspect("equal"); ax.axis("off")
        paint(ax, p, (56 - p["w"]) / 2, (40 - p["h"]) / 2, lw=1.0, big=True)
        ax.set_xlim(-6, 62); ax.set_ylim(-12, 48)
        g = grams(p)
        top = max(q["z0"] + q["h"] for q in p["parts"])
        ax.text(28, 45, f'{p["key"]}  {TIPURI[p["key"]][0]}', color="w", fontsize=18, ha="center", weight="bold")
        ax.text(28, -5, f'{p["w"]:.0f} x {p["h"]:.0f} x {top:.1f} mm   {p["fit"]} pe un pat', color="#e6e8ec", fontsize=12, ha="center")
        ax.text(28, -10, "   ".join(f"{k} {v:.1f} g" for k, v in g.items()), color="#e6e8ec", fontsize=12, ha="center")
    m = len(plates)
    for j, (pname, items) in enumerate(plates):
        ax = fig.add_axes([0.01 + j / m, 0.02, 0.96 / m, 0.42])
        ax.set_facecolor(BG); ax.set_aspect("equal"); ax.axis("off")
        ax.add_patch(Rectangle((0, 0), PLATE, PLATE, fc="#3c4048", ec="#8a8f98"))
        ax.add_patch(Rectangle((15, 220), 35, 30, fc="none", ec=ORANGE, ls="--", lw=0.8))
        for p, x, y in items:
            paint(ax, p, x, y, lw=0.3)
        ax.set_xlim(-5, PLATE + 5); ax.set_ylim(-5, PLATE + 20)
        ax.text(PLATE / 2, PLATE + 8, f"Pat {j + 1}: {pname}", color="w", fontsize=10, ha="center")
    fig.savefig(path, dpi=100, facecolor=fig.get_facecolor())


def build(name, title, sample_groups, full_keys):
    """sample_groups: liste de tipuri care pot sta pe acelasi pat fara sa amestece culorile pe acelasi strat."""
    pieces = {k: piece(k) for k in full_keys}
    plates = [(f"MOSTRE - cate 2 din {', '.join(g)}", mostre({k: pieces[k] for k in g})) for g in sample_groups]
    for k in full_keys:
        best = None
        for rot in (False, True):
            q = piece(k, rot)
            items = fill(lambda i, q=q: q)
            if best is None or len(items) > len(best):
                best = items
        pieces[k]["fit"] = len(best)
        plates.append((f"{k} {TIPURI[k][0]} x{len(best)}", best))
    write_3mf(OUT / f"{name}.3mf", plates, title)
    draw(plates, pieces, OUT / f"{name}.png")
    return {k: dict(mm=[round(p["w"], 1), round(p["h"], 1)], pe_pat=p["fit"], grame=grams(p)) for k, p in pieces.items()}


def juriu(n=12):
    """Pentru cei 10 jurati (+2 rezerva): pat 1 = n x D + n x E, pat 2 = n x B (toate pe baza alba, cum le-a printat el).
    Pe fiecare pat culorile stau in straturi separate, deci 2 schimbari de filament."""
    d, e, f = piece("D"), piece("E"), piece("B")
    p1 = fill(lambda i: d if i < n else e, limit=2 * n)
    p2 = fill(lambda i: f, limit=n)
    assert len(p1) == 2 * n and len(p2) == n, (len(p1), len(p2))
    write_3mf(OUT / "brelocuri_juriu.3mf", [(f"Juriu - {n} D + {n} E (alb)", p1), (f"Juriu - {n} B (fara puncte)", p2)], "Brelocuri Lerna juriu")
    draw([(f"{n} D + {n} E", p1), (f"{n} B", p2)], {"D": dict(d, fit=n), "E": dict(e, fit=n), "B": dict(f, fit=n)}, OUT / "brelocuri_juriu.png")


def rezerva(n=5):
    """Rezerva: n x D + n x E + n x B pe un singur pat (toate pe baza alba, ca la juriu)."""
    d, e, b = piece("D"), piece("E"), piece("B")
    seq = [d] * n + [e] * n + [b] * n
    p1 = fill(lambda i: seq[min(i, len(seq) - 1)], limit=3 * n)
    assert len(p1) == 3 * n, len(p1)
    write_3mf(OUT / "brelocuri_rezerva.3mf", [(f"Rezerva - {n} D + {n} E + {n} B", p1)], "Brelocuri Lerna rezerva")
    draw([(f"{n} D + {n} E + {n} B", p1)], {"D": dict(d, fit=n), "E": dict(e, fit=n), "B": dict(b, fit=n)}, OUT / "brelocuri_rezerva.png")


def contururi_svg():
    """Conturul real al lui D, E, F (mm, marime 1:1) pentru cartonasul pe care se prind brelocurile."""
    out = {}
    for k in "DEB":
        q = piece(k)
        h = q["h"]
        path = ""
        for part in q["parts"][:1]:
            for poly in part["sec"].to_polygons():
                pts = " L ".join(f"{x:.2f} {h - y:.2f}" for x, y in poly)
                path += f"M {pts} Z "
        out[k] = dict(w=round(q["w"], 2), h=round(h, 2), d=path.strip())
    (OUT / "contururi.json").write_text(json.dumps(out))


def main():
    global TOWER, WT
    OUT.mkdir(exist_ok=True)
    if "terminal" in sys.argv[1:]:
        TOWER, WT = (0.0, 165.0, 70.0, 256.0), (15, 175)   # 6 schimbari in primele 2 straturi: turnul e mai mare
        print(json.dumps(build("brelocuri_terminal", "Brelocuri Lerna terminal", [["G"]], ["G"]), ensure_ascii=False)); return
    if "poza" in sys.argv[1:]:
        TOWER, WT = (0.0, 165.0, 70.0, 256.0), (15, 175)
        print(json.dumps(build("brelocuri_poza", "Brelocuri Lerna poza", [["H"]], ["H"]), ensure_ascii=False)); return
    if "juriu" in sys.argv[1:]:
        juriu(); contururi_svg(); print("juriu ok"); return
    if "rezerva" in sys.argv[1:]:
        rezerva(); print("rezerva ok"); return
    rep = {}
    if "v1" in sys.argv[1:]:
        rep.update(build("brelocuri_lerna_v1_ABC", "Brelocuri Lerna v1", [["A", "B", "C"]], ["A", "B", "C"]))
    rep.update(build("brelocuri_lerna_v2_DEF", "Brelocuri Lerna v2", [["D", "E", "B"], ["F"]], ["D", "E", "F", "B"]))
    (OUT / "report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False))
    print(json.dumps(rep, ensure_ascii=False))


if __name__ == "__main__":
    main()
