"""Every printed part of Lerna, in device coordinates (assembled), plus simple models of
the bought parts for the fit check and the renders."""
import math

import cadquery as cq

import params as P

V = cq.Vector


# ------------------------------------------------------------------ helpers
def box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def to_face(s):
    """Face-local (x, u, Z out of the face) -> device."""
    return s.rotate(V(0, 0, 0), V(1, 0, 0), 75.0).translate(V(*P.FACE_C))


def cyl(x, u, r, d0, d1):
    """Cylinder on the face axis, from depth d0 to d1 behind the outer surface (local)."""
    return cq.Solid.makeCylinder(r, d1 - d0, V(x, u, -d1))


def rrect(x, u, w, h, r, d0, d1):
    """Rounded rectangle prism centred at (x, u), depth d0..d1 (local)."""
    s = cq.Workplane("XY").rect(w, h).extrude(d1 - d0).edges("|Z").fillet(r).val()
    return s.translate(V(x, u, -d1))


def ring(x, u, r0, r1, d0, d1):
    return cyl(x, u, r1, d0, d1).cut(cyl(x, u, r0, d0 - 1, d1 + 1))


def union(shapes):
    out = shapes[0]
    for s in shapes[1:]:
        out = out.fuse(s)
    return out.clean()


def compound(shapes):
    return cq.Compound.makeCompound(shapes)


def profile_prism(pts, x0, x1):
    """Polygon in the (y, z) side profile, extruded from x0 to x1."""
    wp = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(pts).close().extrude(x1 - x0)
    return wp.val()


def _bed_flare(body, to_local, from_local):
    """A rounding that ends flat on the bed droops in its lowest 1.46 mm (steeper than 45 deg).
    Below the point where the rounding reaches 45 deg, grow the section at 45 deg instead.
    Local frame: Z = out of the face that lies on the bed, Z = 0 on that face."""
    h = P.R_EDGE * (1 - math.cos(math.radians(45)))
    loc = to_local(body)
    sec = cq.Workplane("XY").add(loc).section(-h).faces().vals()
    flare = [cq.Workplane("XY", origin=(0, 0, -h)).add(f).wires().toPending().extrude(h, taper=45).val() for f in sec]
    return from_local(loc.fuse(*flare).clean())


def outer_body():
    pts = [(0, 0), (P.D, 0), (P.D, P.H), (P.TOP_Y, P.H)]
    prism = profile_prism(pts, -P.W / 2, P.W / 2)
    body = prism.fillet(P.R_EDGE, prism.Edges())
    # the face (body print) and the back (cap print) lie on the bed
    fc = V(*P.FACE_C)
    body = _bed_flare(body, lambda s: s.translate(-fc).rotate(V(0, 0, 0), V(1, 0, 0), -75.0),
                      lambda s: s.rotate(V(0, 0, 0), V(1, 0, 0), 75.0).translate(fc))
    body = _bed_flare(body, lambda s: s.translate(V(0, -P.D, 0)).rotate(V(0, 0, 0), V(1, 0, 0), 90.0),
                      lambda s: s.rotate(V(0, 0, 0), V(1, 0, 0), -90.0).translate(V(0, P.D, 0)))
    return body


def cavity():
    t = math.tan(P.TILT)
    off = P.T_FACE / math.cos(P.TILT)
    z0, z1 = P.WALL, P.H - P.WALL
    pts = [(z0 * t + off, z0), (P.D + 10, z0), (P.D + 10, z1), (z1 * t + off, z1)]
    return profile_prism(pts, -P.W / 2 + P.WALL, P.W / 2 - P.WALL)


# ------------------------------------------------------------------ text
def _text_faces(text, width):
    def faces(size):
        s = cq.Workplane("XY").text(text, size, 1.0, fontPath=P.FONT, halign="center", valign="center").val()
        return [f for f in s.Faces() if f.normalAt().z < -0.99]
    f10 = faces(10.0)
    bb = compound(f10).BoundingBox()
    fs = faces(10.0 * width / bb.xlen)
    bb = compound(fs).BoundingBox()
    c = V((bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2, 0)
    return [f.translate(-c) for f in fs]


def _offset_face(f, d):
    """Grow (d > 0) or shrink (d < 0) a planar face with holes."""
    outer = f.outerWire().offset2D(d, "arc")[0]
    holes = []
    for w in f.innerWires():
        a, b = w.offset2D(d, "arc")[0], w.offset2D(-d, "arc")[0]
        la, lb = a.BoundingBox().xlen, b.BoundingBox().xlen
        holes.append((a if la < lb else b) if d > 0 else (a if la > lb else b))
    return cq.Face.makeFromWires(outer, holes)


def logo_solids(grow, z0, z1):
    out = []
    for f in _text_faces(P.LOGO_TEXT, P.LOGO_W):
        g = _offset_face(f, grow) if grow else f
        s = cq.Solid.extrudeLinear(g, V(0, 0, z1 - z0))
        out.append(s.moved(cq.Location(V(0, P.LOGO_Y, z0))))   # translate() breaks the offset letters
    return out


# ------------------------------------------------------------------ face features (local)
def grille_holes(cx):
    thru, blind = [], []
    p = P.GRILLE_PITCH
    rows = int(P.GRILLE_DIMPLE_R / (p * 0.866)) + 1
    for j in range(-rows, rows + 1):
        y = j * p * 0.866
        off = (p / 2) if j % 2 else 0.0
        for i in range(-rows - 1, rows + 2):
            x = i * p + off
            r = math.hypot(x, y)
            if r + P.GRILLE_HOLE_D / 2 <= P.GRILLE_OPEN_R:
                thru.append(cyl(cx + x, P.SPK_U + y, P.GRILLE_HOLE_D / 2, -1, P.T_FACE + 0.5))
            elif r + P.GRILLE_HOLE_D / 2 <= P.GRILLE_DIMPLE_R:
                blind.append(cyl(cx + x, P.SPK_U + y, P.GRILLE_HOLE_D / 2, -1, P.DIMPLE_DEPTH))
    return thru, blind


def button_list():
    """(name, x, u, (knob r, proud, flange r), colour)"""
    d = P.DPAD_PITCH
    return [(n, P.DPAD_X + dx, P.BTN_U + du, P.DPAD_CAP, P.BLACK)
            for n, dx, du in (("sus", 0, d), ("jos", 0, -d), ("stanga", -d, 0), ("dreapta", d, 0))]


def panel_buttons():
    """A and B: his 12 mm panel push buttons, (name, x, u)."""
    return [("B", P.B_X, P.B_U), ("A", P.A_X, P.A_U)]


def face_cuts_local():
    cuts = []
    for sx in (-1, 1):
        cx = sx * P.SPK_X
        thru, blind = grille_holes(cx)
        cuts += thru + blind
        cuts.append(ring(cx, P.SPK_U, P.RIM_R[0] - P.PRESS, P.RIM_R[1] + P.PRESS, -1, P.RIM_GROOVE))
    cuts.append(rrect(0, P.SCR_U, *P.LCD_OPEN, 1.0, -1, P.T_FACE + 1))
    for x, u in P.BEZEL_PEGS:
        cuts.append(cyl(x, u, 1.25, -1, 1.8))
    # the KMR header's solder joints stand out of the board front: a shallow groove behind them
    gu = 16 * 2.54 / 2 + 1.0
    # 21 Nov test: the joints sit closer to the glass than the photos said, so the groove now runs
    # from 2 mm outside the pin row right into the glass opening (no ridge left between them)
    cuts.append(box(P.KMR_PIN_X - 2.0, -P.LCD_OPEN[0] / 2 + 0.5, P.SCR_U - gu, P.SCR_U + gu, -(P.T_FACE + 1), -(P.T_FACE - 0.9)))
    for _, x, u, (kr, _, _), _ in button_list():
        cuts.append(cyl(x, u, kr + P.CAP_HOLE_CLEAR, -1, P.T_FACE + 1))
    for _, x, u in panel_buttons():
        cuts.append(cyl(x, u, P.PB_HOLE / 2, -1, P.T_FACE + 1))
    return cuts


def face_adds_local():
    """Bosses and collars on the back of the face, plus their pilot holes."""
    adds, pilots = [], []
    for sx in (-1, 1):
        cx = sx * P.SPK_X
        adds.append(ring(cx, P.SPK_U, P.COLLAR_R[0], P.COLLAR_R[1], P.T_FACE - 0.5, P.COLLAR_D))
        for a in (45, 135, 225, 315):
            x = cx + P.SPK_HOLE_R * math.cos(math.radians(a))
            u = P.SPK_U + P.SPK_HOLE_R * math.sin(math.radians(a))
            adds.append(cyl(x, u, P.SPK_BOSS_R, P.T_FACE - 0.5, P.COLLAR_D))
            pilots.append(cyl(x, u, P.SPK_PILOT / 2, P.COLLAR_D - 7.0, P.COLLAR_D + 1))
    # screen: two ribs along the board's top and bottom edges, hot-glue dams (the glass in the face
    # opening locates the screen). The bottom one stays between the D-pad and the A button.
    t, c = P.SCR_RIB
    for su, (xa, xb) in ((1, (-20.0, 20.0)), (-1, (-2.0, 12.0))):
        u_in = P.SCR_U + su * (P.KMR_U / 2 + c)
        u0, u1 = sorted((u_in, u_in + su * t))
        adds.append(box(xa, xb, u0, u1, -P.D_RIB, -(P.T_FACE - 0.5)))
    for x, u in P.CARRIER_BOSSES:
        adds.append(cyl(x, u, 3.0, P.T_FACE - 0.5, P.D_CARRIER))
        pilots.append(cyl(x, u, P.M25_PILOT / 2, P.D_CARRIER - 5.5, P.D_CARRIER + 1))
    return adds, pilots


# ------------------------------------------------------------------ floor: ESP32 tray, amplifier and buck trays
def esp_y():
    """y range of the ESP32 PCB: USB end 0.3 from the back plate."""
    y1 = P.D - P.T_BACK - 0.3
    return y1 - P.ESP_PCB[0], y1


def esp_tray():
    """Plinth + side walls, open at the back (USB end); the plinth front is a 30 deg ramp so
    the shell prints face down without supports."""
    L, Wd, _ = P.ESP_PCB
    t, h = P.ESP_WALL
    y0, _ = esp_y()
    x0, x1 = P.ESP_X - Wd / 2 - P.FIT - t, P.ESP_X + Wd / 2 + P.FIT + t
    yb0, yb1 = y0 - P.FIT - t, P.Y_SPLIT
    zp, zt = P.WALL + P.ESP_PLINTH, P.WALL + P.ESP_PLINTH + h
    # the plinth starts 8 behind the board front (the foam carries the board), so its 25 deg
    # front ramp stays behind the button carrier; side walls locate the board, the back plate
    # stops it, the Dupont plugs push it down onto the foam
    yp = y0 + 8.0
    run = (zp - P.WALL + 0.5) / math.tan(math.radians(25))
    plinth = profile_prism([(yp - run, P.WALL - 0.5), (yb1, P.WALL - 0.5), (yb1, zp), (yp, zp)], x0, x1)
    walls = [box(x0, x0 + t, yb0, yb1, P.WALL - 0.5, zt), box(x1 - t, x1, yb0, yb1, P.WALL - 0.5, zt)]
    ramp = plinth
    return union([plinth, *walls])


def floor_tray(cx, cy, w, d):
    a, b = w + 2 * P.FIT, d + 2 * P.FIT
    t = 1.2
    tray = box(cx - a / 2 - t, cx + a / 2 + t, cy - b / 2 - t, cy + b / 2 + t, 0.5, P.WALL + P.TRAY_H)
    tray = tray.cut(box(cx - a / 2, cx + a / 2, cy - b / 2, cy + b / 2, P.WALL, P.WALL + P.TRAY_H + 1))
    tray = tray.cut(box(cx - 5, cx + 5, cy - b / 2 - t - 1, cy + b / 2 + t + 1, P.WALL, P.WALL + P.TRAY_H + 1))  # wire gaps
    return tray


def lm_ledge():
    """Shelf on the right chamber wall that carries the LM2596's bottom edge (foam tape holds it
    to the wall); short ends stop it sliding."""
    ly, lz, pt, ph = P.LM
    x1 = P.DIVIDER_X[0] + 0.5
    x0 = P.DIVIDER_X[0] - P.LM_FOAM - pt - 1.5
    y0, y1 = P.LM_Y0 - P.FIT, P.LM_Y0 + ly + P.FIT
    z = P.LM_Z0 - P.FIT
    # 45 deg underside: it prints face down as a wall, but keep it self-supporting either way
    shelf = profile_prism([(y0 + 6, z - 2.0), (y1 - 6, z - 2.0), (y1 - 6, z), (y0 + 6, z)], x0, x1)
    under = cq.Workplane("XZ", origin=(0, y0 + 6, 0)).polyline([(x0, z - 2.0), (x1, z - 2.0), (x1, z - 2.0 - (x1 - x0))]).close().extrude(-(y1 - y0 - 12)).val()
    stops = [box(x0, x1, ya, yb, z - 2.0, z + 6.0) for ya, yb in ((y0 - 1.5, y0), (y1, y1 + 1.5))]
    stops = [s.fuse(cq.Workplane("XZ", origin=(0, ya, 0)).polyline([(x0, z - 2.0), (x1, z - 2.0), (x1, z - 2.0 - (x1 - x0))]).close().extrude(-(yb - ya)).val())
             for s, (ya, yb) in zip(stops, ((y0 - 1.5, y0), (y1, y1 + 1.5)))]
    return union([shelf, under, *stops])


# ------------------------------------------------------------------ printed parts
def shell():
    body = outer_body().cut(cavity()).cut(box(-200, 200, P.Y_SPLIT, 200, -10, 200))
    inner = cavity()
    walls = [box(sx0, sx1, 0, P.DIVIDER_END_Y, 0, P.H)
             for sx0, sx1 in ((P.DIVIDER_X[0], P.DIVIDER_X[1]), (-P.DIVIDER_X[1], -P.DIVIDER_X[0]))]
    ribs = []
    for x0, x1, z0, z1 in P.RIBS:
        for sx in (-1, 1):
            a, b = sorted((sx * x0, sx * x1))
            y1, yf = P.Y_SPLIT, P.Y_SPLIT - P.RIB_LEN
            if z0 < P.H / 2:   # on the floor: 25 deg ramp in front (it is a ceiling when printed face down)
                run = (z1 - z0) / math.tan(math.radians(25))
                pts = [(yf - run, z0 - 0.5), (y1, z0 - 0.5), (y1, z1), (yf, z1)]
            else:              # under the top: up to 60 deg is fine
                run = (z1 - z0) / math.tan(math.radians(55))
                pts = [(yf, z0), (y1, z0), (y1, z1 + 0.5), (yf - run, z1 + 0.5)]
            ribs.append(profile_prism(pts, a, b))
    floor = [esp_tray(), floor_tray(*P.PAM_XY, *P.PAM), lm_ledge()]
    # OCC booleans: tools that overlap each other must be separate arguments, never one compound
    inside = [w.intersect(inner) for w in walls + ribs] + [f.intersect(inner) for f in floor]
    adds, pilots = face_adds_local()
    body = body.fuse(*inside, *[to_face(a) for a in adds]).clean()
    cuts = [to_face(c) for c in face_cuts_local() + pilots]
    for x, z in P.CAP_SCREWS:
        cuts.append(cq.Solid.makeCylinder(P.M3_PILOT / 2, P.CAP_PILOT_DEPTH + 1, V(x, P.Y_SPLIT + 1, z), V(0, -1, 0)))
    for sx in (-1, 1):
        y, z, w, h = P.WIRE_HOLE
        x0 = P.DIVIDER_X[0] - 0.5 if sx > 0 else -(P.DIVIDER_X[1] + 0.5)   # only the wall, not the ESP32 tray
        slot = cq.Workplane("YZ", origin=(x0, 0, 0)).center(y, z).slot2D(h, w, 90).extrude(P.DIVIDER_X[1] - P.DIVIDER_X[0] + 1.0).val()
        cuts.append(slot)
    for x, y in P.FEET:
        cuts.append(cq.Solid.makeCylinder(P.FOOT_HOLE[0], P.FOOT_HOLE[1] + 1, V(x, y, -1)))
    cuts += logo_solids(P.PRESS, P.H - P.LOGO_DEPTH, P.H + 1)
    mx, my = P.MIC_XY
    for hx, hy in P.MIC_HOLES:
        cuts.append(cq.Solid.makeCylinder(P.MIC_HOLE_D / 2, P.WALL + 2, V(mx + hx, my + hy, P.H - P.WALL - 1)))
    pd, pdepth = P.MIC_POCKET
    cuts.append(cq.Solid.makeCylinder(pd / 2, pdepth + 1, V(mx, my, P.H - P.WALL - 1)))
    return body.cut(*cuts).clean()


def back_cap():
    outer = outer_body()
    cap = outer.intersect(box(-200, 200, P.Y_SPLIT, 200, -10, 200))
    cap = cap.cut(cavity().intersect(box(-200, 200, 0, P.D - P.T_BACK, -10, 200)))
    y_in = P.D - P.T_BACK
    adds = []
    for sx in (-1, 1):                         # ribs in line with the chamber walls (foam seals the chambers)
        a, b = sorted((sx * P.DIVIDER_X[0], sx * P.DIVIDER_X[1]))
        adds.append(box(a, b, P.Y_SPLIT, y_in + 0.5, P.WALL - 0.5, P.H - P.WALL + 0.5))
    for x, z in P.CAP_SCREWS:
        adds.append(cq.Solid.makeCylinder(4.0, y_in - P.Y_SPLIT + 0.5, V(x, P.Y_SPLIT, z), V(0, 1, 0)))
    # DC jack: thin the plate to 2.4 around it is already the case; a flat pad inside for the nut
    dx, dz = P.DC_XZ
    cap = cap.fuse(*adds).clean()
    cuts = []
    n, pitch, sw, sh, zc = P.VENT
    for i in range(n):
        x = (i - (n - 1) / 2) * pitch
        cuts.append(cq.Workplane("XZ", origin=(x, 0, zc)).slot2D(sh, sw, 90).extrude(-200).val())
    uw, uh, ur = P.ESP_USB_CUT
    cuts.append(cq.Workplane("XZ", origin=(P.ESP_X, 0, usb_z())).rect(uw, uh).extrude(-200).edges("|Y").fillet(ur).val())
    cuts.append(cq.Solid.makeCylinder(P.DC_HOLE / 2, 20, V(dx, P.D - 10, dz), V(0, 1, 0)))
    px, pz = P.PWR_XZ
    cuts.append(cq.Solid.makeCylinder(P.PWR_HOLE / 2, 20, V(px, P.D - 10, pz), V(0, 1, 0)))
    cuts.append(cq.Solid.makeCylinder(P.PWR_HOLE / 2 + 1.4, P.T_BACK - P.PWR_PANEL + 3, V(px, P.D - P.PWR_PANEL, pz), V(0, -1, 0)))
    for x, z in P.CAP_SCREWS:
        cuts.append(cq.Solid.makeCylinder(P.M3_CLEAR / 2, 20, V(x, P.Y_SPLIT - 1, z), V(0, 1, 0)))
        cuts.append(cq.Solid.makeCone(P.M3_CLEAR / 2, 3.4, 1.71, V(x, P.D - 1.71, z), V(0, 1, 0)))   # 90 deg countersink
        cuts.append(cq.Solid.makeCylinder(3.4, 2, V(x, P.D, z), V(0, 1, 0)))
    return cap.cut(*cuts).clean()


def usb_z():
    """Micro-USB axis: the board lies upside down on foam, the connector hangs 1.4 below the PCB."""
    return P.WALL + P.ESP_PLINTH + P.ESP_FOAM - 1.4


def bezel():
    bw, bh, br = P.BEZEL
    plate = rrect(0, P.SCR_U, bw, bh, br, -P.BEZEL_PROUD, 0)
    plate = cq.Workplane().add(plate).faces(">Z").edges().chamfer(0.6).val()
    win = rrect(0, P.SCR_U, *P.WINDOW, 1.5, -P.BEZEL_PROUD - 1, 1)
    win_ch = cq.Workplane("XY", origin=(0, P.SCR_U, P.BEZEL_PROUD - 1.0)).rect(*P.WINDOW).workplane(offset=1.01).rect(P.WINDOW[0] + 2.02, P.WINDOW[1] + 2.02).loft().val()
    pegs = [cyl(x, u, 1.1, -0.1, 1.6) for x, u in P.BEZEL_PEGS]
    return to_face(plate.cut(win, win_ch).fuse(*pegs).clean())


def rim(sx):
    r0, r1 = P.RIM_R[0] + P.PRESS, P.RIM_R[1] - P.PRESS
    half = (r1 - r0) / 2
    prof = (cq.Workplane("XZ").moveTo(r0, -P.RIM_GROOVE).lineTo(r1, -P.RIM_GROOVE).lineTo(r1, 0)
            .ellipseArc(half, P.RIM_H, 0, 180, startAtCurrent=True, sense=1).close())
    s = prof.revolve(360, (0, 0, 0), (0, 1, 0)).val()
    return to_face(s.translate(V(sx * P.SPK_X, P.SPK_U, 0)))


def cap(name):
    for n, x, u, (kr, proud, fr), col in button_list():
        if n == name:
            knob = cyl(x, u, kr, -proud, P.D_FLANGE)
            knob = cq.Workplane().add(knob).faces(">Z").edges().fillet(0.8).val()
            flange = cyl(x, u, fr, P.D_FLANGE, P.D_PLUNGER)
            return to_face(knob.fuse(flange).clean()), col
    raise KeyError(name)


def carrier():
    x0, x1, u0, u1 = P.CARRIER
    plate = rrect((x0 + x1) / 2, (u0 + u1) / 2, x1 - x0, u1 - u0, 3.0, P.D_CARRIER, P.D_CARRIER + P.CARRIER_T)
    adds, cuts = [], []
    for _, x, u, _, _ in button_list():
        s = P.SW_BODY
        for su in (-1, 1):   # walls only above and below the switch: the legs leave at the sides
            adds.append(box(x - s / 2, x + s / 2, u + su * (s / 2 + 0.6) - 0.6, u + su * (s / 2 + 0.6) + 0.6,
                            -P.D_CARRIER - 0.01, -(P.D_CARRIER - 2.0)))
        for lx in (-1, 1):
            cuts.append(box(x + lx * P.SW_LEG_X - 0.7, x + lx * P.SW_LEG_X + 0.7, u - 3.0, u + 3.0,
                            -P.D_CARRIER - P.CARRIER_T - 1, -P.D_CARRIER + 1))
    for x, u in P.CARRIER_BOSSES:
        cuts.append(cyl(x, u, P.M25_CLEAR / 2, P.D_CARRIER - 1, P.D_CARRIER + P.CARRIER_T + 1))
    return to_face(plate.fuse(*adds).cut(*cuts).clean())


def logo():
    return compound(logo_solids(-P.PRESS, P.H - P.LOGO_DEPTH, P.H))


def foot(x, y):
    r, h, pr, pl = P.FOOT
    return cq.Solid.makeCylinder(r, h, V(x, y, -h)).fuse(cq.Solid.makeCylinder(pr, pl, V(x, y, 0))).clean()


def printed():
    """name -> (shape in device coords, AMS slot, print rotation about X in degrees)."""
    out = {
        "carcasa": (shell(), P.CREAM, 105.0),
        "capac_spate": (back_cap(), P.CREAM, -90.0),
        "rama_ecran": (bezel(), P.BLACK, 105.0),
        "suport_butoane": (carrier(), P.CREAM, -75.0),
        "inel_grila_stanga": (rim(-1), P.CREAM, -75.0),
        "inel_grila_dreapta": (rim(1), P.CREAM, -75.0),
        "logo_lerna": (logo(), P.ORANGE, 180.0),
    }
    for n, *_ in button_list():
        s, col = cap(n)
        out[f"buton_{n}"] = (s, col, -75.0)
    for i, (x, y) in enumerate(P.FEET):
        out[f"picior_{i + 1}"] = (foot(x, y), P.BLACK, 0.0)
    return out


# ------------------------------------------------------------------ bought parts (simple models)
def tft_model():
    """KMR-1.8 (envelope), landscape: glass in the face opening, PCB behind it, the 16-pin header
    along the left edge: solder joints in front, Dupont plugs straight back, SD socket on the back."""
    gx, gu, gt = P.LCM
    glass = rrect(0, P.SCR_U, gx, gu, 0.3, P.GLASS_FRONT_D, P.GLASS_FRONT_D + gt)
    bx0, bx1 = P.KMR_X
    h = P.KMR_U / 2
    pcb = box(bx0, bx1, P.SCR_U - h, P.SCR_U + h, -P.D_PCB_BACK, -P.D_PCB_FRONT)
    hx, hu = P.KMR_PIN_X, 16 * 2.54 / 2
    stubs = box(hx - 1.0, hx + 1.0, P.SCR_U - hu, P.SCR_U + hu, -P.D_PCB_FRONT, -(P.D_PCB_FRONT - P.KMR_PIN_STUB))
    dupont = box(hx - 1.3, hx + 1.3, P.SCR_U - hu - 0.3, P.SCR_U + hu + 0.3, -(P.D_PCB_BACK + 2.5 + 14.0), -P.D_PCB_BACK)
    sx, su, sh, sx0 = P.KMR_SD
    sd = box(bx0 + sx0, bx0 + sx0 + sx, P.SCR_U + h - su, P.SCR_U + h, -(P.D_PCB_BACK + sh), -P.D_PCB_BACK)
    return to_face(compound([glass, pcb, stubs, dupont, sd]))


def speaker(sx):
    cx = sx * P.SPK_X
    d0 = P.COLLAR_D + 1.0            # 1 mm foam
    frame = rrect(cx, P.SPK_U, P.SPK_FRAME, P.SPK_FRAME, 4.0, d0, d0 + 3.0)
    body = cyl(cx, P.SPK_U, P.SPK_BODY_D / 2, d0 + 3.0, d0 + P.SPK_DEPTH)
    term = rrect(cx, P.SPK_U, 16, 10, 1, d0 + P.SPK_DEPTH, d0 + P.SPK_DEPTH + P.SPK_TERM)
    return to_face(compound([frame, body, term]))


def switches():
    out = []
    for _, x, u, _, _ in button_list():
        out.append(box(x - 3, x + 3, u - 3, u + 3, -P.D_CARRIER, -(P.D_CARRIER - 3.5)))
        out.append(cyl(x, u, 1.75, P.D_PLUNGER, P.D_CARRIER - 3.5))
    return to_face(compound(out))


def mic_model():
    mx, my = P.MIC_XY
    z1 = P.H - P.WALL + P.MIC_POCKET[1]            # capsule top, in its pocket
    cd, ch = P.MIC_CAPSULE
    px, py, pt, back = P.MIC_PCB
    zc = z1 - ch                                    # PCB top
    capsule = cq.Solid.makeCylinder(cd / 2, ch, V(mx, my, zc))
    pcb = box(mx - px / 2, mx + px / 2, my + back - py, my + back, zc - pt, zc)
    pins = box(mx - px / 2 + 1.0, mx + px / 2 - 1.0, my + back - py, my + back - py + 2.6, zc - pt - 2.5 - 14.0, zc - pt)
    return compound([capsule, pcb, pins])


def esp_model():
    """Upside down: components (module, USB) under the PCB, pins up with Dupont plugs."""
    L, Wd, t = P.ESP_PCB
    y0, y1 = esp_y()
    zc = P.WALL + P.ESP_PLINTH + P.ESP_FOAM          # component face of the PCB
    x0, x1 = P.ESP_X - Wd / 2, P.ESP_X + Wd / 2
    pcb = box(x0, x1, y0, y1, zc, zc + t)
    module = box(P.ESP_X - 9.0, P.ESP_X + 9.0, y0 + 0.5, y0 + 26.0, zc - 3.2, zc)
    usb = box(P.ESP_X - 3.9, P.ESP_X + 3.9, y1 - 5.5, y1 + 0.6, zc - 2.9, zc)
    pins = [box(sx * 12.7 + P.ESP_X - 1.3, sx * 12.7 + P.ESP_X + 1.3, y0 + 4.0, y1 - 8.0, zc + t, zc + t + 2.5 + 14.0)
            for sx in (-1, 1)]
    return compound([pcb, module, usb, *pins])


def amp_model():
    cx, cy = P.PAM_XY
    w, d = P.PAM
    return box(cx - w / 2, cx + w / 2, cy - d / 2, cy + d / 2, P.WALL, P.WALL + 12.0)


def buck_model():
    """LM2596 upright on the right chamber wall, components towards the middle."""
    ly, lz, pt, ph = P.LM
    xb = P.DIVIDER_X[0] - P.LM_FOAM          # solder side
    y0, z0 = P.LM_Y0, P.LM_Z0
    pcb = box(xb - pt, xb, y0, y0 + ly, z0, z0 + lz)
    parts_ = box(xb - pt - ph, xb - pt, y0 + 1.0, y0 + ly - 1.0, z0 + 1.0, z0 + lz - 1.0)
    return compound([pcb, parts_])


def panel_button_model(name):
    for n, x, u in panel_buttons():
        if n == name:
            cr, fr, h = P.PB_HEAD
            head = cyl(x, u, fr, -2.0, 0).fuse(cyl(x, u, cr, -h, -2.0))
            nut = cyl(x, u, P.PB_NUT_R, P.T_FACE, P.T_FACE + P.PB_NUT_T)
            body = cyl(x, u, P.PB_BODY_R, P.T_FACE + P.PB_NUT_T, P.T_FACE + P.PB_DEPTH)
            return to_face(compound([head, nut, body]))
    raise KeyError(name)


def power_switch_model():
    px, pz = P.PWR_XZ
    r, depth, term = P.PWR_BODY
    y_panel = P.D - P.PWR_PANEL
    flange = cq.Solid.makeCylinder(P.PWR_FLANGE_R, 3.0, V(px, P.D, pz), V(0, 1, 0))
    body = cq.Solid.makeCylinder(r, depth, V(px, y_panel, pz), V(0, -1, 0))
    pins = box(px - 6.0, px + 6.0, y_panel - depth - term, y_panel - depth, pz - 2.0, pz + 2.0)
    return compound([flange, body, pins])


def dc_model():
    dx, dz = P.DC_XZ
    return box(dx - 6.0, dx + 6.0, P.D - P.T_BACK - 16.0, P.D - P.T_BACK, dz - 6.0, dz + 6.0)   # body d~11 x 10 + tabs


def bought():
    return {
        "ecran": tft_model(),
        "difuzor_stanga": speaker(-1), "difuzor_dreapta": speaker(1),
        "comutatoare": switches(), "microfon": mic_model(),
        "esp32": esp_model(), "pam8610": amp_model(), "coborator": buck_model(), "mufa_dc": dc_model(),
        "buton_A_panou": panel_button_model("A"), "buton_B_panou": panel_button_model("B"),
        "intrerupator": power_switch_model(),
    }


from pathlib import Path  # noqa: E402
P_ROOT = Path(__file__).resolve().parent


# ------------------------------------------------------------------ test plate (17 Nov)
import functools  # noqa: E402

shell = functools.lru_cache(maxsize=None)(shell)


def _flat_from_face(s):
    """Face slice -> flat on the bed, outer face down (z = 0), inside up."""
    return s.translate(-V(*P.FACE_C)).rotate(V(0, 0, 0), V(1, 0, 0), -75.0).rotate(V(0, 0, 0), V(1, 0, 0), 180.0)


def face_slice(x0, x1, u0, u1, depth):
    return _flat_from_face(shell().intersect(to_face(box(x0, x1, u0, u1, -depth, 1.0))))


def _label(txt, x, y, top, size=3.6, depth=0.6):
    s = cq.Workplane("XY").text(txt, size, depth + 1, fontPath=P.FONT, halign="center", valign="center").val()
    return s.translate(V(x, y, top - depth))


def _tile(w, h, x, y, t):
    return cq.Workplane("XY").rect(w, h).extrude(t).edges("|Z").fillet(2.0).val().translate(V(x, y, 0))


def hole_plate():
    """One flat 2.4 plate (the face thickness) with every hole whose size depends on his parts:
    big buttons 12.0 / 12.3 / 12.6, DC jack 8 / 9 / 10 / 11 / 11.2 / 12, power rocker 20.0 / 20.4
    (thinned to 1.6 like the back plate). Numbers engraved next to each hole."""
    t = P.T_FACE
    tiles, cuts = [], []
    # row 1: big buttons (12.3 is what the box has), room for the 16 nut on the back
    for i, d in enumerate((12.0, 12.3, 12.6)):
        x = 9.5 + i * 19
        tiles.append(_tile(19, 23, x, 11.5, t))
        cuts += [cq.Solid.makeCylinder(d / 2, t + 2, V(x, 9.5, -1)), _label(f"{d:.1f}", x, 19.6, t, size=3.2)]
    # row 2: DC jack (11.2 is what the box has now)
    x = 0.0
    for d in (8.0, 9.0, 10.0, 11.0, 11.2, 12.0):
        w = d + 4.0
        tiles.append(_tile(w, d + 10.0, x + w / 2, 23 + (d + 10.0) / 2, t))
        cuts += [cq.Solid.makeCylinder(d / 2, t + 2, V(x + w / 2, 23 + d / 2 + 2.0, -1)),
                 _label(f"{d:g}", x + w / 2, 23 + d + 6.3, t, size=3.0)]
        x += w - 0.01
    # row 3: power rocker 20.0 (what the box has), thinned to PWR_PANEL from the inside (top here)
    d, cx = P.PWR_HOLE, 13.25
    tiles.append(_tile(26.5, 33, cx, 40 + 16.5, t))
    cuts += [cq.Solid.makeCylinder(d / 2, t + 2, V(cx, 57.5, -1)),
             cq.Solid.makeCylinder(d / 2 + 1.4, t, V(cx, 57.5, P.PWR_PANEL)),
             _label(f"{d:.0f}", cx + 10.5, 71.5, t, size=3.0)]
    plate = tiles[0].fuse(*tiles[1:]).clean()
    return plate.cut(*cuts).clean()


def esp_gauge():
    """Two tray walls the real distance apart: the ESP32 must drop in between without force."""
    L, Wd, _ = P.ESP_PCB
    t, h = P.ESP_WALL
    a = Wd + 2 * P.FIT
    base = box(-a / 2 - t, a / 2 + t, 0, 12, 0, 1.6)
    walls = [box(-a / 2 - t, -a / 2, 0, 12, 0, 1.6 + h), box(a / 2, a / 2 + t, 0, 12, 0, 1.6 + h)]
    return base.fuse(*walls).clean()


def mic_slice():
    mx, my = P.MIC_XY
    s = shell().intersect(box(mx - 9, mx + 9, my - 9, my + 9, P.H - P.WALL - 1.0, P.H + 1))
    return s.rotate(V(0, 0, 0), V(1, 0, 0), 180.0).translate(V(0, 0, P.H))


def speaker_coupon():
    """1.6 mm plate the size of the speaker frame: the collar circle and the 4 screw holes where the
    box has them. Lay the speaker on it: the 4 holes must line up with the frame holes."""
    f = P.SPK_FRAME + 4.0
    plate = cq.Workplane("XY").rect(f, f).extrude(1.6).edges("|Z").fillet(4.0).val()
    cuts = [cq.Solid.makeCylinder(P.COLLAR_R[0], 4, V(0, 0, -1))]
    for a in (45, 135, 225, 315):
        x, y = P.SPK_HOLE_R * math.cos(math.radians(a)), P.SPK_HOLE_R * math.sin(math.radians(a))
        cuts.append(cq.Solid.makeCylinder(P.SPK_HOLE_D / 2, 4, V(x, y, -1)))
    return plate.cut(*cuts).clean()


def coupons():
    """Plate 5: print it before the box. Real slices of the box where his parts go (screen, D-pad
    with its carrier and caps, microphone) plus a hole plate for every part with an unsure size."""
    out = {
        "test_ecran": (face_slice(P.KMR_X[0] - 1.5, P.KMR_X[1] + 1.5, P.SCR_U - P.KMR_U / 2 - 2.5,
                                  P.SCR_U + P.KMR_U / 2 + 2.5, P.D_RIB + 0.5), P.CREAM, 0.0),
        "test_cruce": (face_slice(P.DPAD_X - 14.0, P.DPAD_X + 14.0, P.BTN_U - 13.0, P.BTN_U + 13.0,
                                  P.D_CARRIER + 0.5), P.CREAM, 0.0),
        "test_suport_cruce": (carrier(), P.CREAM, -75.0),
        "test_microfon": (mic_slice(), P.CREAM, 0.0),
        "test_gauri": (hole_plate(), P.CREAM, 0.0),
        "test_tavita_esp32": (esp_gauge(), P.CREAM, 0.0),
        "test_difuzor": (speaker_coupon(), P.CREAM, 0.0),
    }
    for n, *_ in button_list():
        s, _ = cap(n)
        out[f"test_buton_{n}"] = (s, P.CREAM, -75.0)
    return out
