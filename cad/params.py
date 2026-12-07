"""Lerna v2 enclosure (10 Nov 2026): every dimension in mm.

v2 = the parts Alexandru actually has: classic ESP32 DOIT DevKit V1 (30 pins), KMR-1.8 SPI TFT
(128 x 160, ST7735S), PAM8610 small board (HCMODU0086), 2 x Dayton DMA45-8, 6 x 6 switches,
INMP441, 12 V adapter into a DC-022B panel jack, mini buck 20 x 10.8 set to 5 V.
16 Nov: his own LM2596 (on the right chamber wall), his red/black 12 mm panel buttons for A/B,
his round rocker as power switch in the back plate. Speakers are really "45310 4 ohm" (not
Dayton) and the screen may become the 8-pin 1.8" module: both wait for his measurements.
v1 (190 x 110 x 90, Waveshare 2.4", ESP32-S3, 2 x MAX98357A, USB-C) is in git (aa8ec55).

Shape: same look as the renders (two round grilles with a rim, screen in a dark bezel, D-pad +
grey B + orange A, "lerna" on top), shrunk around the new parts: 180 x 88 x 76 (172 in the first v2 draft put the grille rims over the rounded edge).

Device frame: x right (seen from the front), y towards the back, z up.
y = 0 is the front bottom edge, z = 0 the underside (feet stick out below it).
Face-local frame: x, u = distance along the face from its middle (up), Z = out of the face.
A depth d behind the outer surface is Z = -d.

Sources:
  [SPK]  Dayton DMA45-8 sheet (mini-terminal docs/INTERFACES.md 6.6)
  [SW]   6 x 6 x 5 tactile switch, Omron B3F footprint
  [LCM]  standard 1.8" 128 x 160 ST7735 glass: 45.83 x 34.00 x 2.80, active area 35.04 x 28.03
         (Waveshare 1.8inch LCD drawing; the glass is the same on every 1.8" module)
  [TFT]  his 8-pin 1.8" module: dead on 17 Nov (no backlight), replaced by the KMR-1.8
  [KMR]  his KMR-1.8 (16 pins + SD): ~44 x 48 from photos IMG_8369/IMG_8342, built as an envelope
  [ESP]  his ESP32 30-pin USB-C (CH340C): 53.3 x 28.3, rows 25.4, USB-C sticks out 2.5 (IMG_8356)
  [PAM]  PAM8610 HCMODU0086 (Sigmanortec): 30 x 25 board
  [LM]   LM2596 module (plain, blue, inductor 470): 43 x 21, ~14 tall. DE MASURAT
  [PB]   12 mm panel push button PBS-33B type: M12 thread, ~16 nut, ~30 behind the panel. DE MASURAT
  [PWR]  round snap-in rocker (KCD1 round): hole 20, ~24 deep + 8 terminals. DE MASURAT
  [DC]   Goobay 11135 EDC 21 L chassis socket (datasheet 06.04.2023): thread d10.8 x 5.4 (panel <= ~3),
         body 10 deep behind it + solder tabs, washer + hex nut
  [MIC]  MAX9814 AGC module (Adafruit-type clone): ~16 x 26 board, d9.7 electret on top
  DESIGN our choice
"""
import math

# ------------------------------------------------------------------ body
W, H, D = 180.0, 88.0, 76.0         # 180: the grille rims stay on the flat face (172 put them over the rounded edge)
TILT = math.radians(15.0)
TOP_Y = H * math.tan(TILT)          # 23.58: where the face meets the top
R_EDGE = 5.0
WALL = 2.4                          # 6 lines of 0.4: stiff enough, 20 % less plastic than 3.0
T_FACE = 2.4
T_BACK = 2.4
Y_SPLIT = D - 5.0                   # seam between the body and the back cap
FACE_C = (0.0, (H / 2) * math.tan(TILT), H / 2)   # middle of the face, outer surface
FACE_HALF = (H / 2) / math.cos(TILT)              # 45.55 along the face
FIT = 0.2                           # FDM clearance per side, parts in pockets
PRESS = 0.05                        # press-fit clearance per side (rings, logo letters)

# ------------------------------------------------------------------ chambers and speakers
DIVIDER_X = (32.6, 35.0)            # chamber walls; the middle bay is 65.2 wide inside
SPK_X = DIVIDER_X[1] + 1.3 + 48.0 / 2        # frame 1.3 from the divider (21 Nov: frame 48, was 46)
SPK_U = 0.0
SPK_FRAME = 48.0                    # [SPK] his order (AliExpress AUIN, Aug 2024): "1.75 Inch Full Range Speaker 4 Ohm 15W Neodymium 48MM"; listing: frame 48x48, height 30, opening 45, holes 38x38, diagonal 53
SPK_HOLE_R = 19.0 * 2 ** 0.5        # [SPK] holes 38 x 38 (diagonal 53.7); 36.0 did not line up on the 21 Nov test
SPK_HOLE_D = 3.4                    # [SPK] coupon only (screws go into pilots in the bosses)
SPK_BODY_D = 40.0                   # [SPK]
SPK_DEPTH = 30.0                    # [SPK] listing: height 30 incl. frame
SPK_TERM = 6.0                      # DESIGN: terminals and wires behind the magnet
GRILLE_HOLE_D = 1.8
GRILLE_PITCH = 2.8                  # hex: open area 37 %
GRILLE_OPEN_R = 19.0                # every hole goes through, all inside the collar (sealed chamber)
GRILLE_DIMPLE_R = 19.0              # = OPEN_R: no blind dimples any more (less overhang)
DIMPLE_DEPTH = 1.6                  # 0.8 skin left in the 2.4 face
COLLAR_R = (23.0, 24.6)             # ring the speaker frame sits on (1 mm foam between); clears the 45 front opening (d41 touched the surround on the 21 Nov test)
COLLAR_D = 9.5                      # collar top: M3 x 8 through the frame = 6.5 engaged
SPK_PILOT = 2.5                     # M3 self-tapping into PLA
SPK_BOSS_R = 3.3
RIM_R = (20.2, 23.0)                # outer edge 82.3 from the middle: 2.7 inside the flat face
RIM_H = 1.4
RIM_GROOVE = 0.6
DIVIDER_END_Y = Y_SPLIT - 1.0       # foam strip seals against the cap rib
WIRE_HOLE = (50.0, 16.0, 10.0, 16.0) # y, z centre, width, height: oval slot through each chamber wall, generous (wires with plugs pass, hot glue after)

# ------------------------------------------------------------------ screen (17 Nov: KMR-1.8, the 8-pin module died)
# KMR-1.8 (blue, 16 pins, SD slot on the back). Glass in portrait on the board, the 16-pin header
# along the edge under the glass, so in the box (landscape) the header is on the LEFT (towards the
# ESP32). Board size from his photos IMG_8369 (back, 2.54 pitch as scale) and IMG_8342 (front, glass
# as scale): about 44 (along the pins) x 48, but the two photos disagree by ~2 mm, so the box is
# built around an ENVELOPE a bit bigger than that: the glass sits in the face opening (it locates the
# screen), the board only needs room behind, two ribs act as hot-glue dams.
SCR_U = 14.0                        # glass centre on the face (12.5 -> 14: room under the board for A and the D-pad)
LCM = (46.70, 34.70, 2.40)          # [LCM] QDTFT1801 datasheet: 46.70+-0.2 x 34.70+-0.2 x 2.4 (backlight outline). 45.83 x 34.0 did not fit (21 Nov test)
LCM_AA = (35.04, 28.03)             # [LCM]
KMR_PIN_SIDE = 4.6                  # [KMR] glass edge to the board edge on the header side (left); 21 Nov: 5.5 put the joint groove too far out (photo IMG_8342: ~4.6, pin row ~2.9 from the glass)
KMR_FAR_SIDE = 3.0                  # [KMR] glass edge to the other board edge (right)  ENVELOPE
KMR_U = 47.0                        # [KMR] board along the header (estimate 44)  ENVELOPE
KMR_T = 1.6
KMR_PIN_FROM_EDGE = 1.7             # [KMR] header row centre from the board edge
KMR_PIN_STUB = 1.4                  # [KMR] solder joints standing out of the board front
KMR_SD = (28.0, 24.0, 3.0, 3.5)     # [KMR] SD socket on the back: x, u, height, x from the header edge (top end)
KMR_TAPE = 0.5                      # glass to PCB (foam tape on these modules)
SCR_RIB = (1.2, 0.3)                # rib thickness, clearance to the board edge
GLASS_FRONT_D = 0.2                 # glass front this far behind the face: it sits in the face opening
LCD_OPEN = (LCM[0] + 0.8, LCM[1] + 0.8)            # opening through the face, locates the glass (+-0.2 tolerance + PLA holes print small)
D_PCB_FRONT = GLASS_FRONT_D + LCM[2] + KMR_TAPE    # 3.5
D_PCB_BACK = D_PCB_FRONT + KMR_T                   # 5.1
D_RIB = D_PCB_BACK + 1.0            # ribs stand 1 mm proud of the board back: room for the glue
KMR_X = (-LCM[0] / 2 - KMR_PIN_SIDE, LCM[0] / 2 + KMR_FAR_SIDE)   # board x range (envelope)
KMR_PIN_X = KMR_X[0] + KMR_PIN_FROM_EDGE
BEZEL = (56.0, 44.0, 5.0)           # covers the opening + 4 each side, corner r
BEZEL_PROUD = 1.6
WINDOW = (41.0, 30.0)               # active area 35.04 x 28.03 + room for its offset on the glass
BEZEL_PEGS = [(sx * 15.0, SCR_U + su * 19.9) for sx in (-1, 1) for su in (-1, 1)]   # between the opening and the bezel edge

# ------------------------------------------------------------------ buttons (6 x 6 x 5 switches)
BTN_U = -23.5                       # D-pad centre; A/B are centred on the same height
DPAD_X = -17.0
DPAD_PITCH = 7.62                   # 3 holes of perfboard pitch
# A and B (16 Nov): two of his 12 mm panel push buttons (PBS-33B type), A red, B black, nut behind the face
# diagonal, like a handheld: B lower left, A upper right. B stays clear of the ESP32 Dupont plugs
# (x <= -1) and of the amplifier, A clear of the screen clamps and the right chamber wall
B_X, B_U = 7.5, BTN_U - 3.5            # body end stays above the floor
A_X, A_U = 23.5, BTN_U + 4.5        # head 3 mm under the screen bezel
PB_HOLE = 12.6                      # [PB] M12 thread through the face; 21 Nov test plate: 12.6 is the one that fits
PB_NUT_R = 8.0                      # [PB] round nut behind the face, ~16  DE MASURAT
PB_NUT_T = 3.0
PB_BODY_R = 7.0                     # [PB] body behind the nut, generous  DE MASURAT
PB_DEPTH = 30.0                     # [PB] face back to the end of the spade terminals  DE MASURAT
PB_HEAD = (5.0, 7.5, 6.0)           # [PB] cap r, flange r, height in front of the face (model only)
DPAD_CAP = (3.6, 2.6, 4.8)          # knob r, proud, flange r
CAP_HOLE_CLEAR = 0.3
D_FLANGE = T_FACE + 0.1             # flange front at rest
D_PLUNGER = 4.4                     # plunger top = cap underside
SW_H = 5.0                          # [SW]
SW_BODY = 6.3                       # pocket for the 6.0 body
SW_LEG_X = 3.25                     # [SW] legs at +-3.25 x +-2.25
D_CARRIER = D_PLUNGER + SW_H        # 9.4: carrier floor front
CARRIER_T = 1.2                     # 22 Nov: 2.0 left the switch legs barely out for soldering; thinned from the back, switch/cap fit unchanged
CARRIER = (-31.6, -3.5, -39.3, BTN_U + 13.0)   # D-pad only; u0: 0.7 above the floor   # x0, x1, u0, u1
CARRIER_BOSSES = [(DPAD_X + sx * 10.5, BTN_U + su * 9.0) for sx in (-1, 1) for su in (-1, 1)]   # between the arms
M25_PILOT = 2.1
M25_CLEAR = 2.9
M3_PILOT = 2.5
M3_CLEAR = 3.4

# ------------------------------------------------------------------ microphone (top, behind the logo)
MIC_XY = (0.0, 60.0)                # far from the speakers and from the screen wires
# 16 Nov: INMP441 not deliverable this week -> MAX9814 AGC module (eMAG DSX5B83BM, analog out to GPIO32).
# Its electret capsule (d9.7) pushes up into a round pocket under 7 sound holes; the board hangs
# below it, towards the front. Hot glue around the capsule.
MIC_HOLES = [(0.0, 0.0)] + [(3.6 * __import__("math").cos(__import__("math").radians(a)),
                             3.6 * __import__("math").sin(__import__("math").radians(a))) for a in range(0, 360, 60)]
MIC_HOLE_D = 2.4                    # 21 Nov: 1.2 barely printed (2-3 of 7 open); 2.4 with 1.2 ribs, outer edge 4.8 < pocket r 5.2
MIC_POCKET = (10.4, 1.0)            # capsule pocket d, depth (1.4 of the 2.4 top stays)
MIC_CAPSULE = (9.7, 6.0)            # [MX] electret d, height incl. its pins  DE MASURAT
MIC_PCB = (16.0, 26.0, 1.6, 5.0)    # [MX] x, y, thickness, capsule centre from the back end of the board  DE MASURAT

# ------------------------------------------------------------------ inside: ESP32, amplifier, buck, jack
ESP_PCB = (53.3, 28.3, 1.6)         # [ESP] his USB-C board (IMG_8356, scaled by the 2.54 pin pitch)
ESP_X = -16.0                       # left half of the bay, USB end against the back plate
ESP_PLINTH = 6.2                    # lifts the USB window clear of the rounded bottom edge
ESP_FOAM = 3.5                      # foam tape under the (upside-down) board, as tall as its parts
ESP_WALL = (1.2, 6.0)               # tray wall thickness, height above the plinth (past the PCB top)
ESP_USB_CUT = (13.0, 9.0, 2.0)      # opening for the micro-USB plug overmould, corner r
PAM = (25.0, 30.0)                  # [PAM] x, y on the floor
PAM_XY = (17.0, 54.0)               # centre; back where the mini buck was, clear of the A/B bodies
# his own LM2596 (16 Nov photo, plain blue board): upright on the right chamber wall, above the
# amplifier, solder side on 2-3 mm foam tape, bottom edge on a ledge
LM = (43.0, 21.0, 1.6, 12.4)        # [LM] board y, z, PCB, tallest part (inductor/caps)  DE MASURAT
LM_FOAM = 2.5
LM_Y0, LM_Z0 = 26.0, 42.0           # board corner on the wall (y back from the face, z up)
TRAY_H = 2.5
DC_XZ = (17.0, 34.0)                # [DC] in the back plate, above the amplifier
DC_HOLE = 12.0                      # [DC] 21 Nov test plate: his round plastic panel jack fits the 12 hole. Was: Goobay 11135 (eMAG 'Mufa DC sasiu 2.1 mm cu lipire'): thread d10.8 x 5.4, nut outside; PLA holes print ~0.2 small
# power switch (16 Nov): his round rocker, snap-in, in the back plate left of the vents
PWR_XZ = (-21.0, 44.0)
PWR_HOLE = 20.0                     # [PWR] flange measured 21.8 (IMG_8363): the 20 mm-hole kind; test coupon checks it
PWR_FLANGE_R = 11.0                 # [PWR] outside, model only
PWR_BODY = (10.0, 24.0, 8.0)        # [PWR] body r, depth behind the panel, terminals  DE MASURAT
PWR_PANEL = 1.6                     # plate thinned around the hole so the snap clips catch
VENT = (7, 6.0, 3.0, 14.0, 64.0)    # n, pitch, width, height, centre z (above the switch)

# ------------------------------------------------------------------ back cap screws
RIBS = [  # x0, x1, z0, z1: blocks the cap screws into (inside the chambers)
    (DIVIDER_X[0], DIVIDER_X[1] + 6.0, WALL, 13.0), (DIVIDER_X[0], DIVIDER_X[1] + 6.0, H - 13.0, H - WALL),
    (W / 2 - WALL - 10.0, W / 2 - WALL, WALL, 13.0), (W / 2 - WALL - 10.0, W / 2 - WALL, H - 13.0, H - WALL),
]
RIB_LEN = 16.0                      # ribs only near the seam, not the full depth
CAP_SCREWS = [(sx * x, z) for sx in (-1, 1) for x, z in ((37.5, 9.5), (37.5, H - 9.5), (W / 2 - 9.5, 9.5), (W / 2 - 9.5, H - 9.5))]   # countersinks stay off the rounded edges
CAP_PILOT_DEPTH = 12.0

# ------------------------------------------------------------------ top logo and feet
LOGO_TEXT = "lerna"
LOGO_W = 40.0
LOGO_Y = 40.0
LOGO_DEPTH = 0.8
FONT = "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"
FEET = [(sx * (W / 2 - 16.0), y) for sx in (-1, 1) for y in (13.0, 64.0)]
FOOT = (5.0, 3.0, 2.0, 2.0)         # pad r, pad h, peg r, peg length
FOOT_HOLE = (2.15, 2.2)

# ------------------------------------------------------------------ colours (AMS slot) for Bambu
CREAM, BLACK, ORANGE, GREY = 1, 2, 3, 4
PB_COLOURS = {"A": "#c8202a", "B": "#151515"}   # his red and black buttons (viewer only)
COLOURS = {CREAM: "#E3D8C5", BLACK: "#2A2622", ORANGE: "#F07A32", GREY: "#6B7480"}
