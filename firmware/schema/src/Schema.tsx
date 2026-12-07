import React from "react";
import { AbsoluteFill } from "remotion";

// ---------- geometrie ----------
type P = [number, number];
const FONT = "'Helvetica Neue', Helvetica, Arial, sans-serif";

// breadboard (jumatate, 30 de coloane)
const BX = 80, BY = 190, BW = 854, BH = 486;
const PITCH = 26;
const col = (i: number) => 140 + (i - 1) * PITCH; // coloana 1..30
const RAIL_PLUS_T = BY + 30, RAIL_MINUS_T = BY + 56;
const rowY: Record<string, number> = { a: 290, b: 316, c: 342, d: 368, e: 394, f: 472, g: 498, h: 524, i: 550, j: 576 };
const RAIL_MINUS_B = 620, RAIL_PLUS_B = 646;
const BTN_Y = (rowY.e + rowY.f) / 2;

// ESP32 (culcat, USB-C in stanga, antena in dreapta)
const EX = 260, EY = 790, EW = 630, EH = 334;
const pinX = (i: number) => EX + 47 + i * 30;
const TOP_Y = EY + 17, BOT_Y = EY + 317;
const TOP = ["VIN", "GND", "D13", "D12", "D14", "D27", "D26", "D25", "D33", "D32", "D35", "D34", "VN", "VP", "EN"];
const BOT = ["3V3", "GND", "D15", "D2", "D4", "D16", "D17", "D5", "D18", "D19", "D21", "RX0", "TX0", "D22", "D23"];

type Buton = { nume: string; gpio: string; pin: string; rand: "sus" | "jos"; idx: number; c: number; culoare: string; text: string };
const BUTOANE: Buton[] = [
  { nume: "STÂNGA", gpio: "13", pin: "D13", rand: "sus", idx: 2, c: 2, culoare: "#f28c28", text: "#1a1a1a" },
  { nume: "DREAPTA", gpio: "14", pin: "D14", rand: "sus", idx: 4, c: 7, culoare: "#f2c230", text: "#1a1a1a" },
  { nume: "A", gpio: "27", pin: "D27", rand: "sus", idx: 5, c: 12, culoare: "#d7263d", text: "#fff" },
  { nume: "SUS", gpio: "33", pin: "D33", rand: "sus", idx: 8, c: 17, culoare: "#2bb673", text: "#fff" },
  { nume: "JOS", gpio: "19", pin: "D19", rand: "jos", idx: 9, c: 22, culoare: "#2d7dd2", text: "#fff" },
  { nume: "B", gpio: "16", pin: "D16", rand: "jos", idx: 5, c: 27, culoare: "#8e44ad", text: "#fff" },
];
const GND_C = "#1c1c1c";

// traseele firelor (capat ESP32 -> capat breadboard)
const TRASEE: Record<string, P[]> = {
  "STÂNGA": [[367, TOP_Y], [367, 768], [330, 722], [240, 680], [218, 630], [218, rowY.j]],
  DREAPTA: [[427, TOP_Y], [427, 768], [402, 722], [356, 662], [348, 622], [348, rowY.j]],
  A: [[457, TOP_Y], [457, 768], [470, 702], [478, 632], [478, rowY.j]],
  SUS: [[547, TOP_Y], [547, 768], [590, 702], [608, 632], [608, rowY.j]],
  JOS: [[577, BOT_Y], [577, 1146], [640, 1166], [900, 1162], [942, 1100], [946, 800], [905, 722], [762, 664], [738, 624], [738, rowY.j]],
  B: [[457, BOT_Y], [457, 1152], [520, 1192], [930, 1192], [974, 1132], [977, 800], [944, 704], [880, 640], [868, 612], [868, rowY.j]],
};
const TRASEU_GND: P[] = [[337, TOP_Y], [337, 768], [222, 744], [62, 706], [48, 560], [48, 320], [66, 256], [140, RAIL_MINUS_T]];

// ---------- fire ----------
const sub = (a: P, b: P): P => [a[0] - b[0], a[1] - b[1]];
const norm = (v: P): P => { const l = Math.hypot(v[0], v[1]) || 1; return [v[0] / l, v[1] / l]; };
const add = (a: P, v: P, k: number): P => [a[0] + v[0] * k, a[1] + v[1] * k];

function smooth(pts: P[]) {
  let d = `M ${pts[0][0]} ${pts[0][1]}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[Math.max(i - 1, 0)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(i + 2, pts.length - 1)];
    const c1: P = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2: P = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += ` C ${c1[0]} ${c1[1]}, ${c2[0]} ${c2[1]}, ${p2[0]} ${p2[1]}`;
  }
  return d;
}

// carcasa neagra a mufei Dupont (mama pe pinul ESP32, tata in breadboard)
const Mufa: React.FC<{ at: P; dir: P; len: number; mama: boolean }> = ({ at, dir, len, mama }) => {
  const ang = (Math.atan2(dir[1], dir[0]) * 180) / Math.PI;
  const w = mama ? 15 : 12;
  return (
    <g transform={`translate(${at[0]} ${at[1]}) rotate(${ang})`}>
      {!mama && <rect x={-7} y={-2} width={8} height={4} fill="#c9c9c9" />}
      <rect x={mama ? -8 : 0} y={-w / 2} width={len} height={w} rx={2} fill="#141414" stroke="#000" strokeWidth={1} />
      <rect x={mama ? -6 : 2} y={-w / 2 + 2} width={len - 4} height={2} fill="#3a3a3a" />
      {mama && <rect x={-5} y={-3} width={6} height={6} fill="#2a2a2a" />}
    </g>
  );
};

const Fir: React.FC<{ pts: P[]; culoare: string; mamaStart?: boolean }> = ({ pts, culoare, mamaStart = true }) => {
  const L1 = mamaStart ? 32 : 22, L2 = 22;
  const d0 = norm(sub(pts[1], pts[0]));
  const n = pts.length;
  const d1 = norm(sub(pts[n - 2], pts[n - 1]));
  const corp: P[] = [add(pts[0], d0, L1 - (mamaStart ? 8 : 0)), ...pts.slice(1, n - 1), add(pts[n - 1], d1, L2)];
  const d = smooth(corp);
  return (
    <g>
      <path d={d} fill="none" stroke="rgba(0,0,0,0.18)" strokeWidth={12} strokeLinecap="round" transform="translate(3 5)" />
      <path d={d} fill="none" stroke="rgba(0,0,0,0.55)" strokeWidth={10} strokeLinecap="round" />
      <path d={d} fill="none" stroke={culoare} strokeWidth={7.5} strokeLinecap="round" />
      <path d={d} fill="none" stroke="rgba(255,255,255,0.35)" strokeWidth={2} strokeLinecap="round" transform="translate(-1.2 -1.2)" />
      <Mufa at={pts[0]} dir={d0} len={L1} mama={mamaStart} />
      <Mufa at={pts[n - 1]} dir={d1} len={L2} mama={false} />
    </g>
  );
};

// ---------- breadboard ----------
const Gaura: React.FC<{ x: number; y: number }> = ({ x, y }) => (
  <g>
    <rect x={x - 5} y={y - 5} width={10} height={10} rx={1.5} fill="#2b2b2b" />
    <rect x={x - 5} y={y - 5} width={10} height={3} rx={1} fill="#111" />
  </g>
);

const Breadboard = () => {
  const cols = Array.from({ length: 30 }, (_, k) => k + 1);
  return (
    <g>
      <rect x={BX + 4} y={BY + 8} width={BW} height={BH} rx={14} fill="rgba(0,0,0,0.12)" />
      <rect x={BX} y={BY} width={BW} height={BH} rx={14} fill="url(#bb)" stroke="#cfc9bb" strokeWidth={2} />
      {/* sant de mijloc */}
      <rect x={BX + 10} y={410} width={BW - 20} height={46} rx={4} fill="#ddd7c9" />
      <rect x={BX + 10} y={410} width={BW - 20} height={6} rx={3} fill="#cbc4b4" />
      {/* sine de alimentare */}
      {[
        [RAIL_PLUS_T - 15, "#d33"], [RAIL_MINUS_T + 15, "#2563c9"],
        [RAIL_MINUS_B - 11, "#2563c9"], [RAIL_PLUS_B + 15, "#d33"],
      ].map(([y, c], k) => (
        <line key={k} x1={BX + 40} x2={BX + BW - 40} y1={y as number} y2={y as number} stroke={c as string} strokeWidth={2.5} />
      ))}
      {[[RAIL_PLUS_T, "+", "#d33"], [RAIL_MINUS_T, "−", "#2563c9"], [RAIL_MINUS_B, "−", "#2563c9"], [RAIL_PLUS_B, "+", "#d33"]].map(([y, s, c], k) => (
        <g key={k}>
          <text x={BX + 22} y={(y as number) + 7} fontSize={22} fontWeight={800} fill={c as string} textAnchor="middle" fontFamily={FONT}>{s}</text>
          <text x={BX + BW - 18} y={(y as number) + 7} fontSize={22} fontWeight={800} fill={c as string} textAnchor="middle" fontFamily={FONT}>{s}</text>
        </g>
      ))}
      {cols.map((i) => [RAIL_PLUS_T, RAIL_MINUS_T, RAIL_MINUS_B, RAIL_PLUS_B].map((y) => <Gaura key={`r${i}-${y}`} x={col(i)} y={y} />))}
      {cols.map((i) => Object.values(rowY).map((y) => <Gaura key={`h${i}-${y}`} x={col(i)} y={y} />))}
      {Object.entries(rowY).map(([r, y]) => (
        <g key={r}>
          <text x={BX + 30} y={y + 5} fontSize={14} fill="#8a8476" textAnchor="middle" fontFamily={FONT}>{r}</text>
          <text x={BX + BW - 16} y={y + 5} fontSize={14} fill="#8a8476" textAnchor="middle" fontFamily={FONT}>{r}</text>
        </g>
      ))}
      {[1, 5, 10, 15, 20, 25, 30].map((i) => (
        <text key={i} x={col(i)} y={596} fontSize={12} fill="#8a8476" textAnchor="middle" fontFamily={FONT}>{i}</text>
      ))}
    </g>
  );
};

// butonul mic 6x6 cu 4 picioare, vazut de sus
const Tact: React.FC<{ cx: number; cy: number; s?: number; legX?: number; legY?: number }> = ({ cx, cy, s = 61, legX = 26, legY = 39 }) => {
  const h = s / 2;
  return (
    <g>
      {[-1, 1].map((sx) => [-1, 1].map((sy) => (
        <g key={`${sx}${sy}`}>
          <rect x={cx + sx * legX - s * 0.06} y={sy < 0 ? cy - legY - 3 : cy + h - 2} width={s * 0.12} height={legY - h + 5} fill="url(#metal)" stroke="#888" strokeWidth={0.8} />
        </g>
      )))}
      <rect x={cx - h + 3} y={cy - h + 5} width={s} height={s} rx={s * 0.06} fill="rgba(0,0,0,0.25)" />
      <rect x={cx - h} y={cy - h} width={s} height={s} rx={s * 0.06} fill="#1d1d1f" stroke="#000" />
      <rect x={cx - h * 0.86} y={cy - h * 0.86} width={s * 0.86} height={s * 0.86} rx={s * 0.04} fill="url(#metal)" stroke="#7d7d7d" />
      {[-1, 1].map((sx) => [-1, 1].map((sy) => (
        <circle key={`p${sx}${sy}`} cx={cx + sx * h * 0.62} cy={cy + sy * h * 0.62} r={s * 0.045} fill="#9a9a9a" stroke="#666" strokeWidth={0.6} />
      )))}
      <circle cx={cx} cy={cy} r={s * 0.3} fill="#0d0d0d" stroke="#000" />
      <circle cx={cx - s * 0.06} cy={cy - s * 0.07} r={s * 0.17} fill="#262626" />
    </g>
  );
};

// ---------- ESP32 ----------
const ESP32 = () => {
  const folosit: Record<string, string> = {};
  BUTOANE.forEach((b) => { folosit[`${b.rand}${b.idx}`] = b.culoare; });
  folosit["sus1"] = GND_C;
  const header = (y: number, nume: string[], rand: "sus" | "jos") => (
    <g>
      <rect x={pinX(0) - 15} y={y - 15} width={450} height={30} rx={2} fill="#121212" stroke="#000" />
      {nume.map((n, i) => (
        <g key={n + i}>
          {folosit[`${rand}${i}`] && <circle cx={pinX(i)} cy={y} r={19} fill="none" stroke={folosit[`${rand}${i}`]} strokeWidth={4} opacity={0.9} />}
          <rect x={pinX(i) - 5} y={y - 5} width={10} height={10} fill="url(#aur)" stroke="#9c7a1c" strokeWidth={0.8} />
          <text x={pinX(i)} y={rand === "sus" ? y + 34 : y - 25} fontSize={12.5} fontWeight={700} fill={folosit[`${rand}${i}`] ? "#fff" : "#c9ccd2"} textAnchor="middle" fontFamily={FONT}>{n}</text>
        </g>
      ))}
    </g>
  );
  return (
    <g>
      <rect x={EX + 5} y={EY + 10} width={EW} height={EH} rx={12} fill="rgba(0,0,0,0.22)" />
      <rect x={EX} y={EY} width={EW} height={EH} rx={12} fill="url(#pcb)" stroke="#050506" strokeWidth={2} />
      {[[EX + 22, EY + 22], [EX + 22, EY + EH - 22], [EX + EW - 22, EY + 22], [EX + EW - 22, EY + EH - 22]].map(([x, y], k) => (
        <g key={k}><circle cx={x} cy={y} r={12} fill="url(#aur)" /><circle cx={x} cy={y} r={7} fill="#e9edf2" /></g>
      ))}
      {/* USB-C */}
      <rect x={EX - 10} y={EY + EH / 2 - 52} width={86} height={104} rx={14} fill="url(#metal)" stroke="#6f6f6f" strokeWidth={1.5} />
      <rect x={EX - 10} y={EY + EH / 2 - 30} width={10} height={60} rx={4} fill="#2b2b2b" />
      {/* EN si BOOT */}
      {[[EY + 70, "EN"], [EY + 228, "BOOT"]].map(([y, t], k) => (
        <g key={k}>
          <rect x={352} y={y as number} width={40} height={32} rx={3} fill="url(#metal)" stroke="#777" />
          <rect x={362} y={(y as number) + 7} width={20} height={18} rx={3} fill="#1a1a1a" />
          <text x={398} y={(y as number) + 21} fontSize={12} fontWeight={700} fill="#c9ccd2" fontFamily={FONT}>{t}</text>
        </g>
      ))}
      {/* CH340C */}
      <g>
        {Array.from({ length: 8 }, (_, i) => (
          <g key={i}>
            <rect x={428 + i * 14} y={926} width={6} height={10} fill="#bdbdbd" />
            <rect x={428 + i * 14} y={978} width={6} height={10} fill="#bdbdbd" />
          </g>
        ))}
        <rect x={420} y={934} width={118} height={46} rx={3} fill="#1e1e20" stroke="#000" />
        <text x={479} y={962} fontSize={13} fill="#77797f" textAnchor="middle" fontFamily={FONT}>CH340C</text>
      </g>
      {/* regulator */}
      <rect x={452} y={858} width={64} height={34} rx={2} fill="#1e1e20" stroke="#000" />
      <rect x={462} y={848} width={44} height={12} fill="#bdbdbd" />
      <text x={484} y={880} fontSize={10} fill="#77797f" textAnchor="middle" fontFamily={FONT}>AMS1117</text>
      {/* LED-uri */}
      <rect x={548} y={1020} width={14} height={8} fill="#e33" /><rect x={548} y={1040} width={14} height={8} fill="#3a7bff" />
      {/* modulul WROOM */}
      <rect x={589} y={851} width={301} height={213} rx={4} fill="#14233a" stroke="#0a1220" />
      <rect x={595} y={857} width={204} height={201} rx={3} fill="url(#can)" stroke="#8d8d8d" strokeWidth={1.5} />
      <text x={697} y={945} fontSize={20} fontWeight={700} fill="#6b6f75" textAnchor="middle" fontFamily={FONT}>ESP-WROOM-32</text>
      <text x={697} y={972} fontSize={13} fill="#7b7f85" textAnchor="middle" fontFamily={FONT}>ESP32-D0WD</text>
      <path d="M 815 870 h 52 v 22 h -40 v 22 h 40 v 22 h -40 v 22 h 40 v 22 h -40 v 22 h 40 v 22 h -40 v 22" fill="none" stroke="#c9a640" strokeWidth={4} />
      {header(TOP_Y, TOP, "sus")}
      {header(BOT_Y, BOT, "jos")}
    </g>
  );
};

// ---------- texte ----------
const T: React.FC<{ x: number; y: number; s?: number; w?: number; c?: string; a?: "start" | "middle" | "end"; children: React.ReactNode }> = ({ x, y, s = 20, w = 400, c = "#1d2330", a = "start", children }) => (
  <text x={x} y={y} fontSize={s} fontWeight={w} fill={c} textAnchor={a} fontFamily={FONT}>{children}</text>
);

const Card: React.FC<{ x: number; y: number; w: number; h: number; titlu: string; children?: React.ReactNode }> = ({ x, y, w, h, titlu, children }) => (
  <g>
    <rect x={x + 3} y={y + 6} width={w} height={h} rx={18} fill="rgba(0,0,0,0.07)" />
    <rect x={x} y={y} width={w} height={h} rx={18} fill="#fff" stroke="#dde2ea" />
    <T x={x + 28} y={y + 44} s={26} w={800}>{titlu}</T>
    {children}
  </g>
);

const DetaliuButon = () => {
  const x = 1010, y = 140, cx = 1170, cy = 400, s = 190, lx = 66, ly = 128;
  const pin = (sx: number, sy: number): P => [cx + sx * lx, cy + sy * (ly + 8)];
  const p1 = pin(-1, -1), p2 = pin(-1, 1), p3 = pin(1, -1), p4 = pin(1, 1);
  return (
    <Card x={x} y={y} w={850} h={500} titlu="Butonul mic cu 4 picioare">
      <T x={x + 28} y={y + 76} s={17} c="#5b6472">văzut de sus, așa cum stă pe breadboard</T>
      <Tact cx={cx} cy={cy} s={s} legX={lx} legY={ly} />
      {/* legaturile din interior */}
      <line x1={p1[0]} y1={p1[1]} x2={p2[0]} y2={p2[1]} stroke="#00b4d8" strokeWidth={6} strokeDasharray="10 8" opacity={0.85} />
      <line x1={p3[0]} y1={p3[1]} x2={p4[0]} y2={p4[1]} stroke="#00b4d8" strokeWidth={6} strokeDasharray="10 8" opacity={0.85} />
      {/* diagonala folosita */}
      <circle cx={p1[0]} cy={p1[1]} r={20} fill="none" stroke={GND_C} strokeWidth={5} />
      <circle cx={p4[0]} cy={p4[1]} r={20} fill="none" stroke="#2bb673" strokeWidth={5} />
      {[[p1, "1"], [p2, "2"], [p3, "3"], [p4, "4"]].map(([p, n], k) => (
        <g key={k}>
          <circle cx={(p as P)[0] + ((p as P)[0] < cx ? -46 : 46)} cy={(p as P)[1]} r={17} fill="#1d2330" />
          <T x={(p as P)[0] + ((p as P)[0] < cx ? -46 : 46)} y={(p as P)[1] + 7} s={19} w={800} c="#fff" a="middle">{n as string}</T>
        </g>
      ))}
      <T x={p1[0] - 70} y={p1[1] - 26} s={17} w={800} c={GND_C} a="middle">GND</T>
      <T x={p4[0]} y={p4[1] + 50} s={17} w={800} c="#1f9d5f" a="middle">pinul ESP32</T>

      <g>
        <rect x={1340} y={250} width={490} height={92} rx={12} fill="#e6f8fc" />
        <T x={1360} y={284} s={19} w={800} c="#03718a">1 cu 2 și 3 cu 4: mereu legate</T>
        <T x={1360} y={314} s={17} c="#1d2330">(linia punctată albastră, prin interior)</T>
        <rect x={1340} y={356} width={490} height={64} rx={12} fill="#f2f4f7" />
        <T x={1360} y={396} s={19} w={800}>Apeși: 1-2 se leagă cu 3-4</T>
        <rect x={1340} y={434} width={490} height={180} rx={12} fill="#e8f7ef" stroke="#2bb673" strokeWidth={2} />
        <T x={1360} y={470} s={21} w={800} c="#1f7a4c">Regula sigură: DIAGONALA</T>
        <T x={1360} y={502} s={18}>Un fir pe piciorul 1 (GND), celălalt</T>
        <T x={1360} y={528} s={18}>pe piciorul 4, din colțul opus (pinul).</T>
        <T x={1360} y={560} s={18}>Merge oricum ai întoarce butonul.</T>
        <T x={1360} y={590} s={16} c="#5b6472">2 și 3 rămân libere.</T>
      </g>
    </Card>
  );
};

const Tabel = () => {
  const x = 1010, y = 664, rows = [...BUTOANE.map((b) => [b.nume, b.pin, `GPIO ${b.gpio}`, b.culoare]), ["toate", "GND", "masă", GND_C]];
  return (
    <Card x={x} y={y} w={850} h={330} titlu="Unde merge fiecare buton">
      <T x={x + 28} y={y + 82} s={15} w={700} c="#7a8392">BUTON</T>
      <T x={x + 270} y={y + 82} s={15} w={700} c="#7a8392">PIN PE ESP32</T>
      <T x={x + 470} y={y + 82} s={15} w={700} c="#7a8392">ÎN COD</T>
      <T x={x + 640} y={y + 82} s={15} w={700} c="#7a8392">FIR</T>
      {rows.map(([n, p, g, c], k) => (
        <g key={k}>
          <rect x={x + 18} y={y + 94 + k * 32} width={814} height={30} rx={6} fill={k % 2 ? "#fff" : "#f5f7fa"} />
          <T x={x + 28} y={y + 116 + k * 32} s={19} w={800}>{n}</T>
          <T x={x + 270} y={y + 116 + k * 32} s={19} w={800}>{p}</T>
          <T x={x + 470} y={y + 116 + k * 32} s={18} c="#5b6472">{g}</T>
          <rect x={x + 640} y={y + 103 + k * 32} width={150} height={12} rx={6} fill={c as string} />
        </g>
      ))}
    </Card>
  );
};

const Pasi = () => {
  const x = 1010, y = 1018;
  const l = [
    "1. Butoanele peste șanțul din mijloc, câte unul la 5 coloane (2, 7, 12, 17, 22, 27).",
    "2. Fir negru lung: GND de lângă VIN → rândul − de sus al breadboard-ului.",
    "3. Câte un fir negru scurt: rândul − → coloana din STÂNGA a fiecărui buton, sus.",
    "4. Câte un fir colorat: pinul ESP32 → coloana din DREAPTA a butonului, jos.",
    "5. Apeși: în Serial Monitor apare „SUS apasat (GPIO 33)”.",
  ];
  return (
    <Card x={x} y={y} w={850} h={204} titlu="Pași">
      {l.map((s, k) => <T key={k} x={x + 28} y={y + 78 + k * 27} s={17}>{s}</T>)}
    </Card>
  );
};

export const Schema: React.FC = () => (
  <AbsoluteFill style={{ background: "#e9edf2" }}>
    <svg width={1920} height={1240} viewBox="0 0 1920 1240">
      <defs>
        <linearGradient id="bb" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#fbfaf6" /><stop offset="1" stopColor="#efebe1" /></linearGradient>
        <linearGradient id="pcb" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#24272e" /><stop offset="1" stopColor="#121318" /></linearGradient>
        <linearGradient id="metal" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#f4f4f4" /><stop offset="0.5" stopColor="#c4c4c4" /><stop offset="1" stopColor="#e2e2e2" /></linearGradient>
        <linearGradient id="can" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#e9eaec" /><stop offset="0.55" stopColor="#c7c9cc" /><stop offset="1" stopColor="#dcdde0" /></linearGradient>
        <linearGradient id="aur" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#ffe48a" /><stop offset="1" stopColor="#c99a2a" /></linearGradient>
      </defs>

      <T x={80} y={78} s={44} w={800}>Lerna · test cu 6 butoane mici</T>
      <T x={80} y={114} s={21} c="#5b6472">ESP32-ul tău cu USB-C, ținut cu USB-ul în stânga · fire Dupont mamă-tată · fără lipituri, fără rezistențe</T>

      <Breadboard />

      {/* etichete deasupra butoanelor */}
      {BUTOANE.map((b) => (
        <g key={b.nume}>
          <rect x={col(b.c + 1) - 58} y={136} width={116} height={46} rx={10} fill={b.culoare} />
          <T x={col(b.c + 1)} y={157} s={b.nume.length > 4 ? 15 : 18} w={800} c={b.text} a="middle">{b.nume}</T>
          <T x={col(b.c + 1)} y={176} s={13} w={700} c={b.text} a="middle">{`${b.pin} · GPIO ${b.gpio}`}</T>
        </g>
      ))}

      {/* butoanele pe breadboard */}
      {BUTOANE.map((b) => <Tact key={b.nume} cx={col(b.c + 1)} cy={BTN_Y} />)}

      {/* fire negre scurte: sina − de sus -> coloana din stanga a butonului, randul a */}
      {BUTOANE.map((b) => (
        <g key={`j${b.nume}`}>
          <line x1={col(b.c)} y1={RAIL_MINUS_T} x2={col(b.c)} y2={rowY.a} stroke="rgba(0,0,0,0.5)" strokeWidth={9} strokeLinecap="round" />
          <line x1={col(b.c)} y1={RAIL_MINUS_T + 6} x2={col(b.c)} y2={rowY.a - 6} stroke={GND_C} strokeWidth={7} />
          <line x1={col(b.c) - 1} y1={RAIL_MINUS_T + 8} x2={col(b.c) - 1} y2={rowY.a - 8} stroke="rgba(255,255,255,0.3)" strokeWidth={1.5} />
          <rect x={col(b.c) - 2} y={RAIL_MINUS_T - 3} width={4} height={8} fill="#cfcfcf" />
          <rect x={col(b.c) - 2} y={rowY.a - 5} width={4} height={8} fill="#cfcfcf" />
        </g>
      ))}

      <ESP32 />
      <DetaliuButon />
      <Tabel />
      <Pasi />

      {/* cablul USB-C spre Mac */}
      <path d={`M ${EX - 10} ${EY + EH / 2} C 200 957, 150 1000, 40 1060`} fill="none" stroke="#3b3f47" strokeWidth={18} strokeLinecap="round" />
      <rect x={EX - 64} y={EY + EH / 2 - 26} width={60} height={52} rx={10} fill="#3b3f47" />
      <T x={60} y={1110} s={17} c="#5b6472">USB-C spre Mac</T>

      {/* firele */}
      <Fir pts={TRASEU_GND} culoare={GND_C} />
      {BUTOANE.map((b) => <Fir key={`f${b.nume}`} pts={TRASEE[b.nume]} culoare={b.culoare} />)}

      <T x={300} y={1232} s={16} c="#5b6472">Ecranul rămâne legat ca până acum: VCC 3V3, GND, SCK 18, SDA 23, RES 22, DC 4, CS 5, BL 21.</T>
    </svg>
  </AbsoluteFill>
);
