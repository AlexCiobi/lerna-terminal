"""Build Lerna: STL per part, one 3MF for Bambu Studio (named objects, one plate per colour),
fit checks, and assembled meshes for viewer.html.

    uv run --with cadquery --with manifold3d --with matplotlib python build.py
"""
import json
import math
import sys
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import cadquery as cq
import manifold3d as mf
import numpy as np

import params as P
import parts

OUT = Path(__file__).resolve().parent / "out"
STL = OUT / "stl"
PLATE = 256.0                  # Bambu P2S bed
PLATE_GAP = 0.2                # Bambu LOGICAL_PART_PLATE_GAP
MARGIN, GAP = 8.0, 6.0


# ------------------------------------------------------------------ meshes
def mesh(shape, tol=0.02, ang=0.15):
    """Indexed, welded triangle mesh (every edge shared by exactly two triangles)."""
    v, t = shape.tessellate(tol, ang)
    v = np.array([p.toTuple() for p in v], dtype=np.float64)
    t = np.array(t, dtype=np.int64)
    key = np.round(v / 1e-4).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    v, t = v[first], inv.reshape(-1)[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    return v, t


def open_edges(t):
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    _, c = np.unique(e, axis=0, return_counts=True)
    return int((c != 2).sum())


def manifold(v, t):
    return mf.Manifold(mf.Mesh(vert_properties=v.astype(np.float32), tri_verts=t.astype(np.uint32)))


def rot_x(v, deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    out = v.copy()
    out[:, 1] = v[:, 1] * c - v[:, 2] * s
    out[:, 2] = v[:, 1] * s + v[:, 2] * c
    return out


def write_stl(path, v, t):
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    rec = np.zeros(len(t), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"], rec["v"] = n, tri
    with open(path, "wb") as f:
        f.write(b"Lerna".ljust(80, b" "))
        f.write(np.uint32(len(t)).tobytes())
        f.write(rec.tobytes())


# ------------------------------------------------------------------ 3MF (Bambu)
def plate_origin(i, n):
    cols = math.ceil(math.sqrt(n)) if math.sqrt(n) != int(math.sqrt(n)) else int(math.sqrt(n))
    row, col = divmod(i, cols)
    s = PLATE * (1 + PLATE_GAP)
    return col * s, -row * s


_NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
       'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
       'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')


def write_3mf(path, objects, plate_names):
    """Bambu Studio project layout (as Bambu itself saves it): one mesh file per object in
    3D/Objects, the main model only references them, plates in Metadata/model_settings.config.
    Without the "Application: BambuStudio" tag Bambu imports it as a plain 3MF and drops the plates.
    objects: [{name, v, t (print orientation, bbox min at 0), ext, plate, pos (x, y)}]"""
    n = max(o["plate"] for o in objects)
    files, res, build, cfg, rels = {}, [], [], [], []
    plates = {i: [] for i in range(1, n + 1)}
    for i, o in enumerate(objects, start=1):
        mid, wid = 2 * i - 1, 2 * i
        v = o["v"]
        c = (v.min(axis=0) + v.max(axis=0)) / 2
        vc = v - c
        vx = "".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{d:.4f}"/>' for a, b, d in vc)
        tx = "".join(f'<triangle v1="{a}" v2="{b}" v3="{d}"/>' for a, b, d in o["t"])
        fn = f"3D/Objects/object_{i}.model"
        files[fn] = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {_NS}>'
                     f'<metadata name="BambuStudio:3mfVersion">1</metadata><resources>'
                     f'<object id="{mid}" type="model"><mesh><vertices>{vx}</vertices><triangles>{tx}</triangles></mesh></object>'
                     f'</resources><build/></model>')
        rels.append(f'<Relationship Target="/{fn}" Id="rel-{i}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        res.append(f'<object id="{wid}" type="model"><components><component p:path="/{fn}" objectid="{mid}" '
                   f'transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object>')
        ox, oy = plate_origin(o["plate"] - 1, n)
        x, y = o["pos"]
        tx_, ty_, tz_ = ox + x + c[0], oy + y + c[1], c[2]
        build.append(f'<item objectid="{wid}" transform="1 0 0 0 1 0 0 0 1 {tx_:.4f} {ty_:.4f} {tz_:.4f}" printable="1"/>')
        cfg.append(f'<object id="{wid}"><metadata key="name" value="{escape(o["name"])}"/>'
                   f'<metadata key="extruder" value="{o["ext"]}"/>'
                   f'<part id="{mid}" subtype="normal_part"><metadata key="name" value="{escape(o["name"])}"/>'
                   f'<metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/></part></object>')
        plates[o["plate"]].append(wid)
    pl = []
    for p, ids in plates.items():
        inst = "".join(f'<model_instance><metadata key="object_id" value="{i}"/><metadata key="instance_id" value="0"/>'
                       f'<metadata key="identify_id" value="{100 + i}"/></model_instance>' for i in ids)
        pl.append(f'<plate><metadata key="plater_id" value="{p}"/><metadata key="plater_name" value="{escape(plate_names[p])}"/>'
                  f'<metadata key="locked" value="false"/>{inst}</plate>')
    model = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {_NS}>'
             '<metadata name="Application">BambuStudio-02.08.02.61</metadata>'
             '<metadata name="BambuStudio:3mfVersion">1</metadata>'
             '<metadata name="Title">Lerna</metadata>'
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


def project_settings():
    """P2S + 0.20mm Standard + 4 x Bambu PLA Matte, generated by the Bambu Studio CLI from its system
    presets (bambu_p2s_settings.json); without it Bambu loads geometry only and drops the plates."""
    d = json.loads((Path(__file__).resolve().parent / "bambu_p2s_settings.json").read_text())
    d["filament_colour"] = [P.COLOURS[i] for i in sorted(P.COLOURS)]
    d["curr_bed_type"] = "Textured PEI Plate"
    return json.dumps(d, indent=4)


def pack(items):
    """Shelf packing on one 256 bed. items: [(name, w, d)] -> {name: (x, y)} lower-left corners."""
    x = y = row = 0.0
    out = {}
    for name, w, d in sorted(items, key=lambda i: -i[2]):
        if x > 0 and x + w > PLATE - 2 * MARGIN:
            x, y, row = 0.0, y + row + GAP, 0.0
        out[name] = (x, y)
        x += w + GAP
        row = max(row, d)
    if y + row > PLATE - 2 * MARGIN:
        raise SystemExit(f"plate overflow: {y + row:.0f}")
    # centre the block on the bed
    wmax = max(out[n][0] + w for n, w, _ in items)
    dmax = max(out[n][1] + d for n, _, d in items)
    dx, dy = (PLATE - wmax) / 2, (PLATE - dmax) / 2
    return {n: (px + dx, py + dy) for n, (px, py) in out.items()}


PLATES = {
    1: ("Carcasa (crem)", ["carcasa"]),
    2: ("Capac spate si piese interioare (crem)", ["capac_spate", "suport_butoane",
                                                   "inel_grila_stanga", "inel_grila_dreapta"]),
    3: ("Rama ecran, cruce, picioare (negru)", ["rama_ecran", "buton_sus", "buton_jos", "buton_stanga", "buton_dreapta",
                                                "picior_1", "picior_2", "picior_3", "picior_4"]),
    4: ("Logo (portocaliu)", ["logo_lerna"]),
    5: ("TEST de potrivire, printeaza-l primul (crem)", ["test_ecran", "test_cruce", "test_suport_cruce", "test_microfon",
                                                         "test_gauri", "test_tavita_esp32", "test_difuzor",
                                                         "test_buton_sus", "test_buton_jos", "test_buton_stanga", "test_buton_dreapta"]),
}


# ------------------------------------------------------------------ checks
def overhang_area(v, t, min_z=0.4):
    """mm2 of faces pointing down more than 45 deg below horizontal... i.e. steeper than 45 deg overhang, off the bed."""
    tri = v[t]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    a = np.linalg.norm(n, axis=1) / 2
    nz = n[:, 2] / (np.linalg.norm(n, axis=1) + 1e-12)
    low = tri[:, :, 2].min(axis=1)
    bad = (nz < -math.cos(math.radians(45)) - 1e-3) & (low > min_z)
    return float(a[bad].sum()), float(a[bad & (nz < -0.98)].sum())


def surface_checks(meshes):
    """Everything on the outside sits on a flat area, at least 1 mm from where the rounded edges start,
    and no part pokes out past the sides, the back or the top."""
    m, bad = 1.0, []
    r = P.R_EDGE
    tan_lo, tan_hi = r / math.tan(math.radians(37.5)), r / math.tan(math.radians(52.5))   # 75 / 105 deg corners
    xf = P.W / 2 - r
    face_u = (-P.FACE_HALF + tan_lo, P.FACE_HALF - tan_hi)
    back_z, top_y, bot_y = (r, P.H - r), (P.TOP_Y + tan_hi, P.D - r), (tan_lo, P.D - r)

    def need(name, lo, hi, a, b):
        if lo < a + m or hi > b - m:
            bad.append(f"{name}: {lo:.1f}..{hi:.1f} outside the flat {a:.1f}..{b:.1f} (margin {m})")

    for sx in (-1, 1):
        c, R = sx * P.SPK_X, P.RIM_R[1]
        need(f"face: grille rim x{sx:+d}", c - R, c + R, -xf, xf)
        need(f"face: grille rim u{sx:+d}", P.SPK_U - R, P.SPK_U + R, *face_u)
    need("face: bezel x", -P.BEZEL[0] / 2, P.BEZEL[0] / 2, -xf, xf)
    need("face: bezel u", P.SCR_U - P.BEZEL[1] / 2, P.SCR_U + P.BEZEL[1] / 2, *face_u)
    for nm, x, u, rr in (("dpad", P.DPAD_X, P.BTN_U, P.DPAD_PITCH + P.DPAD_CAP[0]),
                         ("B", P.B_X, P.B_U, P.PB_HEAD[1]), ("A", P.A_X, P.A_U, P.PB_HEAD[1])):
        need(f"face: button {nm} x", x - rr, x + rr, -xf, xf)
        need(f"face: button {nm} u", u - rr, u + rr, *face_u)
    for x, z in P.CAP_SCREWS:
        need(f"back: countersink ({x:.0f},{z:.0f}) x", x - 3.4, x + 3.4, -xf, xf)
        need(f"back: countersink ({x:.0f},{z:.0f}) z", z - 3.4, z + 3.4, *back_z)
    uw, uh, _ = P.ESP_USB_CUT
    need("back: USB window x", P.ESP_X - uw / 2, P.ESP_X + uw / 2, -xf, xf)
    need("back: USB window z", parts.usb_z() - uh / 2, parts.usb_z() + uh / 2, *back_z)
    need("back: DC hole z", P.DC_XZ[1] - P.DC_HOLE / 2, P.DC_XZ[1] + P.DC_HOLE / 2, *back_z)
    px, pz = P.PWR_XZ
    need("back: power switch x", px - P.PWR_FLANGE_R, px + P.PWR_FLANGE_R, -xf, xf)
    need("back: power switch z", pz - P.PWR_FLANGE_R, pz + P.PWR_FLANGE_R, *back_z)
    vx0 = -(P.VENT[0] - 1) / 2 * P.VENT[1] - P.VENT[2] / 2
    if px + P.PWR_FLANGE_R > vx0 - m and pz + P.PWR_FLANGE_R > P.VENT[4] - P.VENT[3] / 2 - m:
        bad.append("back: power switch flange over the vents")
    n, pitch, sw, sh, zc = P.VENT
    need("back: vents x", -(n - 1) / 2 * pitch - sw / 2, (n - 1) / 2 * pitch + sw / 2, -xf, xf)
    need("back: vents z", zc - sh / 2, zc + sh / 2, *back_z)
    bb = parts.compound(parts.logo_solids(0, P.H - 1, P.H)).BoundingBox()
    need("top: logo x", bb.xmin, bb.xmax, -xf, xf)
    need("top: logo y", bb.ymin, bb.ymax, *top_y)
    mx, my = P.MIC_XY
    need("top: mic y", my - P.MIC_POCKET[0] / 2, my + P.MIC_POCKET[0] / 2, *top_y)   # round capsule pocket
    for x, y in P.FEET:
        need(f"bottom: foot ({x:.0f},{y:.0f}) x", x - P.FOOT[0], x + P.FOOT[0], -xf, xf)
        need(f"bottom: foot ({x:.0f},{y:.0f}) y", y - P.FOOT[0], y + P.FOOT[0], *bot_y)
    for k, (v, t, e, _) in meshes.items():
        if k.startswith("test_") or k in ("~intrerupator", "~buton_A_panou", "~buton_B_panou"):
            continue   # bought parts that stick out by design
        if np.abs(v[:, 0]).max() > P.W / 2 + 0.01 or v[:, 1].max() > P.D + 0.01 or v[:, 2].max() > P.H + 0.01:
            bad.append(f"{k} pokes out of the body: x {np.abs(v[:, 0]).max():.1f}, y {v[:, 1].max():.1f}, z {v[:, 2].max():.1f}")
    return bad


def main():
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    STL.mkdir(exist_ok=True)
    pr = parts.printed()
    pr.update(parts.coupons())
    print(f"parts built in {time.time() - t0:.0f} s", flush=True)
    bo = parts.bought()
    print(f"bought parts in {time.time() - t0:.0f} s", flush=True)

    report = {"parts": {}, "clashes": [], "plates": {}}
    meshes, mans = {}, {}
    for name, (shape, ext, rot) in pr.items():
        v, t = mesh(shape)
        oe = open_edges(t)
        m = manifold(v, t)
        meshes[name] = (v, t, ext, rot)
        mans[name] = m
        pv = rot_x(v, rot)
        pv -= pv.min(axis=0)
        ov, flat = overhang_area(pv, t)
        size = pv.max(axis=0)
        report["parts"][name] = {"open_edges": oe, "status": str(m.status()), "volume_cm3": round(m.volume() / 1000, 2),
                                 "print_size": [round(s, 1) for s in size], "overhang_mm2": round(ov, 1),
                                 "flat_ceiling_mm2": round(flat, 1), "triangles": len(t)}
        write_stl(STL / f"{name}.stl", pv, t)
        print(f"  {name:20s} open={oe} {m.status()} vol={m.volume() / 1000:7.2f} cm3 size={size.round(1)} overhang={ov:.0f} mm2", flush=True)

    bman = {}
    for name, shape in bo.items():
        v, t = mesh(shape, 0.05, 0.3)
        try:
            bman[name] = manifold(v, t)
            if bman[name].status() != mf.Error.NoError:
                raise ValueError
        except Exception:
            bman[name] = mf.Manifold.batch_boolean([manifold(*mesh(so, 0.05, 0.3)) for so in shape.Solids()], mf.OpType.Add)
        meshes["~" + name] = (*mesh(shape, 0.1, 0.3), 0, 0)

    allm = {**mans, **{"~" + k: v for k, v in bman.items()}}
    names = list(allm)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if a.startswith("~") and b.startswith("~") or a.startswith("test_") or b.startswith("test_"):
                continue
            vol = (allm[a] ^ allm[b]).volume()
            if vol > 0.5:
                report["clashes"].append([a, b, round(vol, 1)])
                print(f"  CLASH {a} x {b}: {vol:.1f} mm3", flush=True)

    report["surface"] = surface_checks(meshes)
    for s in report["surface"]:
        print("  SURFACE " + s, flush=True)

    # net air volume of each speaker chamber (inside the walls, behind the face, minus the speaker)
    cav = manifold(*mesh(parts.cavity().intersect(parts.box(-200, 200, -10, P.D - P.T_BACK, -10, 200)), 0.05, 0.3))
    solid = mf.Manifold.batch_boolean([mans["carcasa"], mans["capac_spate"]], mf.OpType.Add)
    for sx, nm in ((-1, "stanga"), (1, "dreapta")):
        x0, x1 = sorted((sx * P.DIVIDER_X[1], sx * (P.W / 2)))
        ch = cav ^ manifold(*mesh(parts.box(x0, x1, -10, 200, -10, 200), 0.05, 0.3))
        net = ch - solid - bman[f"difuzor_{nm}"]
        report[f"chamber_{nm}_cm3"] = round(net.volume() / 1000, 1)
        print(f"  chamber {nm}: {net.volume() / 1000:.0f} cm3 net", flush=True)

    # 3MF: one plate per colour
    objs = []
    for p, (title, members) in PLATES.items():
        items = []
        for nm in members:
            v, t, ext, rot = meshes[nm]
            pv = rot_x(v, rot)
            pv -= pv.min(axis=0)
            items.append((nm, pv[:, 0].max(), pv[:, 1].max()))
        pos = pack(items)
        report["plates"][p] = title
        for nm, w, d in items:
            v, t, ext, rot = meshes[nm]
            pv = rot_x(v, rot)
            pv -= pv.min(axis=0)
            objs.append({"name": nm, "v": pv, "t": t, "ext": ext, "plate": p, "pos": pos[nm]})
    write_3mf(OUT / "lerna.3mf", objs, {p: v[0] for p, v in PLATES.items()})
    # the file to print: plates 1-4 only, no fit-test plate
    write_3mf(OUT / "lerna_print.3mf", [o for o in objs if o["plate"] != 5], {p: v[0] for p, v in PLATES.items() if p != 5})
    (OUT / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    # assembled meshes for the browser viewer (out/view.html)
    view = OUT / "view"
    view.mkdir(exist_ok=True)
    manifest = []
    for k, (v, t, e, _) in meshes.items():
        if k.startswith("test_"):
            continue
        fn = k.replace("~", "cumparat_") + ".stl"
        write_stl(view / fn, v, t)
        manifest.append({"name": k, "file": fn, "color": P.COLOURS.get(e) or {
            "~ecran": "#15181d", "~esp32": "#20262e", "~pam8610": "#3d2b6b", "~coborator": "#1d4d8f",
            "~mufa_dc": "#111111", "~microfon": "#1c2a6b",
            "~buton_A_panou": P.PB_COLOURS["A"], "~buton_B_panou": P.PB_COLOURS["B"], "~intrerupator": "#b0141c"}.get(k, "#3a3a3a"), "bought": k.startswith("~")})
    (view / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(f"done in {time.time() - t0:.0f} s -> {OUT / 'lerna.3mf'}")
    return 1 if report["clashes"] or report["surface"] or any(r["open_edges"] for r in report["parts"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
