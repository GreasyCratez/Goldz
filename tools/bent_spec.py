"""bent_spec.py - Goldz's BENT page: the overdrive's board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Goldz's board).

The board: a 9 V battery (BT1) feeding a buffer (U1), a gain stage (U2) with its clip diodes (D1, D2), a summing stage
(U4), the tone stage (U5), the output amp (U6) and the coupling caps. The bends:
  SAG     a tired battery clipped across the rail on a pot      -> the rail droops under a hard hit, the bias walks
  FIZZ    a cap bodged from the op-amp's output to its input    -> it rings on its rail, a buzz that grows with the signal
  RECT    two diodes bodged across the output                   -> a rectifier: the octave up
  LEAK    a worn electrolytic in the coupling path              -> the sound chokes in the gaps
  MUD     a fat film cap across the coupling cap                -> the lows ride in
  HISS    a noisy transistor in the buffer's input              -> hiss that follows the signal
  DIODE   three jumpers on the clip diodes                      -> Stock / Flip (one diode turned round) / Open (out)
  BEND    the toggle that switches all of it in (down = the stock pedal)
Verdigris solder mask (aged copper green), a rocking horse with a record crate on its back in the copper, REV GC-71.

Q-Links in COLUMNS (the house direction): left column (bank 1) Sag, Fizz, Rect, Leak; right column (bank 2)
Mud, Hiss, Diode, BEND. The two-column layout, the verdigris mask and the horse are registered here at import (the
Slicez way), so bent_board.py stays identical to MoodRing's master.
"""

import bent_board as bb

# ---- Goldz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("verdigris", dict(sub=(12, 52, 46), pour=(44, 128, 110), hi=(58, 148, 128), hi2=(86, 176, 152),
                                      hatch=(70, 160, 138), panel=(6, 26, 24), line=(222, 242, 232),
                                      dim=(190, 222, 208), edge=(8, 38, 34), bevel=(64, 150, 128)))

_mascot_mask = bb.mascot_mask


def _horse_mask(kind, x, y, s=1.0):
    """A rocking horse with a record crate on its back, in the copper pour, a few rocker lines and a trail of dust."""
    if kind != "rocking horse":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    def ell(cx, cy, rx, ry, fill=255):
        a, b = T(cx - rx, cy - ry), T(cx + rx, cy + ry)
        d.ellipse([bb.P(a[0]), bb.P(a[1]), bb.P(b[0]), bb.P(b[1])], fill=fill)

    def thick(points, w):
        d.line(bb.pts([T(*q) for q in points]), fill=255, width=bb.PW(w * s), joint="curve")

    ell(120, 112, 60, 27)                                                       # the barrel body
    poly([(150, 96), (176, 44), (208, 36), (214, 56), (190, 106), (164, 128)])    # the neck
    poly([(198, 34), (244, 40), (262, 66), (248, 78), (218, 68), (198, 54)])      # the head and muzzle
    poly([(206, 30), (212, 8), (222, 32)])                                       # the ear
    ell(232, 52, 3.4, 3.4, 0)                                                    # the eye
    for k in range(5):                                                           # the mane, five tufts
        poly([(176 + k * 6 - 8, 52 + k * 11), (160 + k * 5 - 14, 60 + k * 13), (172 + k * 6, 66 + k * 11)])
    poly([(70, 96), (44, 66), (24, 74), (30, 112), (58, 124)])                   # the tail
    for (a, b, c, e) in ((152, 124, 192, 176), (136, 126, 164, 178), (84, 126, 66, 178), (98, 126, 90, 178)):
        poly([(a, b), (a + 16, b - 2), (c + 8, e), (c - 6, e)])                  # four legs
    r = bezier_pts((20, 196), (90, 226), (200, 226), (268, 190), 40)             # the rocker, thick
    thick(r, 11)
    ell(112, 70, 1, 1, 0)
    poly([(88, 66), (150, 66), (150, 104), (88, 104)])                           # the record crate on its back
    for k in range(3):
        poly([(93, 74 + k * 10), (145, 74 + k * 10), (145, 77 + k * 10), (93, 77 + k * 10)], 0)   # slats
    poly([(98, 56), (140, 54), (142, 68), (100, 70)])                            # two sleeves sticking out
    poly([(106, 46), (132, 44), (134, 58), (108, 60)])
    for k, (cx, cy) in enumerate(((284, 214), (298, 220), (310, 212))):
        dots.append((T(cx, cy)[0], T(cx, cy)[1], (5 - k) * s))
    extras.append((bb.bezier(T(-10, 150), T(0, 120), T(14, 112), T(30, 100), 30), 2.0))
    return m, extras, dots


def bezier_pts(p0, p1, p2, p3, n=40):
    return bb.bezier(p0, p1, p2, p3, n)


bb.mascot_mask = _horse_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
BT1 = (400, 64)          # the 9 V battery (top left corner)
U1 = (700, 100)          # buffer
Q1 = (700, 196)          # noisy transistor in the buffer's input
C3 = (810, 214)          # FIZZ cap, output to input
U2 = (690, 300)          # gain stage
D12 = (840, 312)         # clip diodes
U4 = (650, 400)          # summing stage
C9 = (780, 420)          # LEAK electrolytic
U5 = (470, 470)          # tone stage
U6 = (870, 120)          # output amp
FC = (700, 528)          # MUD film cap
JMP = (850, 470)         # DIODE jumpers


def parts(d, lyr):
    _ = lyr
    bb.battery_9v(d, BT1[0], BT1[1], 150, 84)
    bb.silk_text(d, (BT1[0], BT1[1] - 30), "BT1", 13)
    bb.dip(d, U1[0], U1[1], 8, 96, 40, ["BUFFER", "TL072"], print_size=13)
    bb.silk_text(d, (U1[0] - 70, U1[1] - 36), "U1", 14)
    bb.ceramic(d, Q1[0], Q1[1], 11, "2N")
    bb.silk_text(d, (Q1[0] - 12, Q1[1] + 20), "Q1", 13)
    bb.ceramic(d, C3[0], C3[1], 9, "47p")
    bb.silk_text(d, (C3[0] - 10, C3[1] + 18), "C3", 13)
    bb.dip(d, U2[0], U2[1], 8, 110, 44, ["GAIN STAGE", "TL072"], print_size=13)
    bb.silk_text(d, (U2[0] - 88, U2[1] - 40), "U2", 14)
    bb.glass_diode(d, D12[0], D12[1] - 14, (214, 190, 140), (20, 20, 20))
    bb.glass_diode(d, D12[0], D12[1] + 14, (214, 190, 140), (20, 20, 20))
    bb.silk_text(d, (D12[0] + 36, D12[1] - 22), "D1", 13)
    bb.silk_text(d, (D12[0] + 36, D12[1] + 6), "D2", 13)
    bb.dip(d, U4[0], U4[1], 8, 96, 40, ["SUM", "TL072"], print_size=13)
    bb.silk_text(d, (U4[0] - 70, U4[1] - 36), "U4", 14)
    bb.electrolytic(d, C9[0], C9[1], 20, "")
    bb.silk_text(d, (C9[0] + 42, C9[1] - 11), "C9 10u", 13)    # beside the cap, clear of the glue and the clip
    bb.dip(d, U5[0], U5[1], 8, 96, 40, ["TONE", "TL072"], print_size=13)
    bb.silk_text(d, (U5[0] - 70, U5[1] - 36), "U5", 14)
    bb.dip(d, U6[0], U6[1], 8, 90, 38, ["OUT", "NE5532"], print_size=13)
    bb.silk_text(d, (U6[0] + 52, U6[1] - 6), "U6", 14)
    bb.film_box(d, FC[0], FC[1], 62, 28, "100n", col=(206, 150, 40))
    bb.silk_text(d, (FC[0] - 28, FC[1] - 36), "C12", 13)
    for k in range(3):
        bb.silk_rect(d, (JMP[0] - 30 + k * 34 - 12, JMP[1] - 10, JMP[0] - 30 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 48, JMP[1] + 16), "JP1  STOCK FLIP OPEN", 12)
    bb.ceramic(d, 590, 330, 9, "10n")
    bb.led(d, 940, 380, 9, (222, 30, 38))
    bb.silk_text(d, (920, 398), "LED", 12)


SPEC = dict(
    mask="verdigris",
    title="GOLDZ",
    rev="REV GC-71",
    mascot=("rocking horse", 392, 150, 0.80),
    seed=71,
    top=[
        dict(kind="knob", param="Sag", name="Sag", pad_dx=LPAD, to=(BT1[0] + 6, BT1[1] + 90),
             path=bb.route_hv(lpad(0), (BT1[0] + 6, BT1[1] + 90))),
        dict(kind="knob", param="Fizz", name="Fizz", pad_dx=LPAD, to=(C3[0] - 20, C3[1] - 4),
             path=bb.route_hv(lpad(1), (C3[0] - 20, C3[1] - 4))),
        dict(kind="knob", param="Rect", name="Rect", pad_dx=LPAD, to=(D12[0] - 46, D12[1]),
             path=bb.route_hv(lpad(2), (D12[0] - 46, D12[1]))),
        dict(kind="knob", param="Leak", name="Leak", pad_dx=LPAD, to=(C9[0] - 24, C9[1] + 8),
             path=bb.route_hv(lpad(3), (C9[0] - 24, C9[1] + 8))),
    ],
    bottom=[
        dict(kind="knob", param="Mud", name="Mud", pad_dx=RPAD, to=(FC[0] + 34, FC[1]),
             path=bb.route_hv(rpad(0), (FC[0] + 34, FC[1]))),
        dict(kind="knob", param="Hiss", name="Hiss", pad_dx=RPAD, to=(Q1[0] + 14, Q1[1] + 6),
             path=bb.route_hv(rpad(1), (Q1[0] + 14, Q1[1] + 6))),
        dict(kind="seg", param="Diode", name="Diode", options=["Stock", "Flip", "Open"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(BT1[0] + 150, BT1[1] + 40), (U1[0] - 52, U1[1] - 10)],                      # battery -> buffer rail
        [(U1[0] + 52, U1[1] + 6), (U6[0] - 46, U6[1] + 6)],                           # buffer -> output
        [(Q1[0] - 14, Q1[1]), (U1[0] - 40, Q1[1]), (U1[0] - 40, U1[1] + 22)],         # transistor -> buffer
        [(U1[0] + 44, U1[1] + 22), (U1[0] + 44, 252), (U1[0] + 44, 350), (U4[0] + 24, U4[1] - 20)],                     # buffer -> sum
        [(U2[0] + 56, U2[1]), (D12[0] - 56, D12[1])],                                 # gain stage -> clip diodes
        [(D12[0] + 40, D12[1]), (U4[0] + 48, U4[1] - 10)],                            # diodes -> sum
        [(U4[0] + 48, U4[1] + 10), (C9[0] - 22, C9[1])],                              # sum -> coupling cap
        [(U5[0] + 48, U5[1]), (U4[0] - 48, U4[1] + 10)],                              # tone -> sum
    ],
    parts=parts,
    tape=[(560, 470, 70, 20, -8, 71)],
    wires=[
        ((C3[0] - 10, C3[1] + 8), (790, 270), (780, 160), (U1[0] + 36, U1[1] + 24), (226, 60, 60)),         # FIZZ
        ((BT1[0] + 80, BT1[1] + 84), (500, 160), (560, 140), (U1[0] - 50, U1[1] + 8), (240, 200, 40)),       # SAG
        ((D12[0] + 14, D12[1] + 24), (928, 386), (952, 250), (U6[0] + 20, U6[1] + 24), (60, 160, 236)),          # RECT (bowed clear of D1 / D2)
    ],
    leads=[((FC[0] - 32, FC[1]), (C9[0] + 6, C9[1] + 20), 20, 160, (220, 40, 40), 70)],                    # MUD
    glue=[(C9[0], C9[1], 36, 28)],
    kapton=[(U5[0] + 4, U5[1] + 30, 70, 14, 6, 71)],
    sticker=(1190, 396),
    notes=[
        (446, 28, "tired battery", 19, -2),
        (850, 164, "make it ring", 19, 3),
        (826, 262, "turn a diode", 19, -3),
        (832, 371, "leaky cap", 19, 4),
        (800, 562, "fat cap = mud", 19, -4),
        (690, 236, "noisy part", 19, 3),
        (860, 420, "pick a diode", 19, 4),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(352, 128), (404, 404)],
    tag=(452, 350),          # clear of every label (it used to sit on D2)
    legend=(360, 534),
)

PRODUCT = "Goldz"
TABS = ["PEDAL", "BENT"]
ACTIVE = 1
DEMO = {"Sag": (0.4, "40 %"), "Fizz": (0.25, "25 %"), "Rect": (0.0, "Off"), "Leak": (0.35, "35 %"),
        "Mud": (0.5, "50 %"), "Hiss": (0.15, "15 %"), "Diode": (1, ""), "Bend": (1, "")}
