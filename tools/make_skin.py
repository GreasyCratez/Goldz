#!/usr/bin/env python3
"""Goldz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The PEDAL page: on the left the pedal as it sits on the floor, drawn from the product photo of the gold overdrive
(briefs/Goldz-ref/): a sandy, mottled gold casting (a drafted top plate with a lit left slope, a shaded right slope and
a bright back edge, over a shaded front whose panel has one lit chamfer), three oxblood cylinder knobs with glossy
grey-brown tops, fluted sides and a pointer fin on the skirt (the GAIN knob on a second, wider step), a small red
lamp, the spaced serif lettering and a tall chrome footswitch on its knurled washer. Our spin: where the real pedal carries its maker's name and its engraved picture, ours carries
GOLDZ, GREASYCRATEZ and a small engraved rocking horse with a record crate on its back. No brand, logo or product name
of the real pedal anywhere. Under it, THE HUMP: the drive path's frequency response.

On the right, the deck (ours, labelled so): three Q-Link columns in the same gold-framed dark panel,
  A  DRIVE    Gain, Treble, Output, Clean Blend
  B  VOICE    Tone, Clip, Bass, Voice (Gold / Hump)
  C  OUTPUT   Tight, Mix, Level, Headroom (18 V / 9 V)
and THE SPLIT (how much of GAIN is clean and how much is clipped) with one big footswitch key. The face knobs turn too
(touch), the lamp is the footswitch parameter, and the chrome footswitch and the big key both toggle it.

BENT: the circuit-bent board (tools/bent_board.py, shared by the family; tools/bent_spec.py), two Q-Link columns:
Sag, Fizz, Rect, Leak | Mud, Hiss, Diode, BEND.

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws live values in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")          # OFL
FONT_SERIF = os.path.join(HERE, "fonts", "DejaVuSerif.ttf")            # Bitstream Vera licence (tools/fonts/LICENSE_DEJAVU)
FONT_SERIF_B = os.path.join(HERE, "fonts", "DejaVuSerif-Bold.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/goldz_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Gain", "Treble", "Output", "Engage", "Blend", "Tone", "Clip", "Bass", "Voice", "Tight", "Mix",
          "Headroom", "Sag", "Fizz", "Rect", "Leak", "Mud", "Hiss", "Diode", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Clip": ["Germanium", "Silicon", "LED"], "Diode": ["Stock", "Flip", "Open"]}
BOOLS = ["Engage", "Voice", "Headroom", "Bend"]
BOOL_TEXT = {"Voice": ["Gold", "Hump"], "Headroom": ["18 V", "9 V"]}
RANGES = {}


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette (sampled from the photo) and geometry
# ------------------------------------------------------------------------------------------------------------------
# The gold itself is painted in draw_pedal(): the photo reads 229,159,94 (left) to 203,126,35 (right) on the top face,
# 145,84,33 on the shaded right slope and 34,13,2 on the front in the top's shadow; ours is the same hue taken a
# little towards satin mustard (232,172,92 to 204,140,56), the front lifted so it still reads as gold.
GOLD_HI = (246, 204, 146)         # the lit ridges and bevels of the paint
INK = (52, 30, 16)                # the serif print and the engraving: one ink for everything on the face
RUBBER = (36, 33, 30)
LED_RED = (255, 40, 28)
LED_UNLIT = (92, 14, 12)
DECK = (19, 17, 15)
ACC = (232, 188, 112)             # the deck's accent (the pedal's gold, as light)
PRINT_W = (242, 236, 226)
VAL_COL = (246, 240, 230)
CLEAN_COL = (240, 214, 150)
DIRTY_COL = (226, 104, 52)
W, HT = 1280, 628
SS = 4

# the pedal: photo coordinates (960 x 694 px photo) map to the screen with one scale
PS = 0.45
PX0, PY0 = 12, 12
PH0 = (15, 45)                    # photo point that sits at (PX0, PY0)


def T(x, y):
    return (PX0 + (x - PH0[0]) * PS, PY0 + (y - PH0[1]) * PS)


KNOB_R = 27                       # cap radius, px
KSTRIP = 88                       # face knob film strip size
KCY = 27                          # the centre of the cap's top disc inside its strip (from the top)
KNOB_C = {"Gain": T(212, 88), "Treble": T(478, 88), "Output": T(744, 88)}
# 0.1.4: the pedal lies on the butcher-block desk. It is still drawn at the size above, on its own layer, and laid down at
# 95 % (Q() is where a point of that drawing ends up on the page).
PED_S, PED_X, PED_Y = 0.95, 16, 17
FACE_S = 84                       # the face knob's film strip cell on the page (the 88 px strip at 95 %)
FS_HIT = 92


def Q(pt):
    return (PED_X + pt[0] * PED_S, PED_Y + pt[1] * PED_S)
LED_C = (53.0, 97.0)
FS_C = T(620, 432)                # footswitch: the centre of its washer on the face
LABEL_Y = 94

# the page: MARGIN of desk all round, the left column (pedal over THE HUMP) and the deck share one bottom line
MARGIN = 26                       # wood showing round the panels
PAGE_T, PAGE_B = MARGIN, HT - MARGIN
HUMP_BOX = (MARGIN, 312, 396, PAGE_B - 312)    # x, y, w, h of the panel
HUMP_DISP = (42, 358, 364, 168)
DX0, DX1 = 444, W - MARGIN
COL_CX = (538, 696, 854)          # Q-Link frames 148 wide, 10 px apart
ROW_CY = (126, 250, 374, 498)
DKNOB = 68
NAME_DY = 13
PILL_DY = 26
VAL_H = 22
CELL_W = 136
QGAP = 6                          # a Q-Link frame stands this far off its cells
CARD_X0, CARD_X1 = 948, 1242
SPLIT_DISP = (962, 68, 266, 190)
KEY_BOX = (960, 446, 270, 112)


def font(path, size):
    return ImageFont.truetype(path, size)


def mont(size, weight=800):
    f = ImageFont.truetype(FONT_MONT, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy, 'lm' = left, 'rm' = right."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2, angle_deg=90):
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    proj = xx * dx + yy * dy
    lo, hi = proj.min(), proj.max()
    t = ((proj - lo) / max(1e-6, hi - lo))[:, :, None]
    c1a, c2a = np.array(c1, np.float32), np.array(c2, np.float32)
    return Image.fromarray(np.clip(c1a + (c2a - c1a) * t, 0, 255).astype(np.uint8), "RGB")


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    r = np.hypot(xx - centre[0] * size, yy - centre[1] * size) / (size / 2)
    t = (np.clip(r, 0, 1) ** power)[:, :, None]
    a, b = np.array(inner, np.float32), np.array(outer, np.float32)
    return Image.fromarray(np.clip(a + (b - a) * t, 0, 255).astype(np.uint8), "RGB")


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


def noise(w, h, seed, blur=0.0, amp=1.0):
    rng = np.random.default_rng(seed)
    n = rng.normal(0, 1, (h, w)).astype(np.float32)
    if blur > 0:
        im = Image.fromarray(np.clip(n * 40 + 128, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(blur))
        n = (np.asarray(im, np.float32) - 128) / 40
    return n * amp


def led_strip(size, colours):
    """The CHECK lamp: a small domed lens set in the black panel. Frame 0 = off (unlit), 1 = on (red).
    A colour of None draws the unlit lens (2026-12-10: off used to be a lit green, so the lamp read "on" both ways)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        unlit = col is None
        if unlit:
            col = LED_UNLIT
        else:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.46, c - big * 0.46, c + big * 0.46, c + big * 0.46], fill=rgba(col, 120))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.09)))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.25, c - big * 0.25, c + big * 0.25, c + big * 0.25], fill=(10, 10, 10, 255))
        lens = radial(big, mix(col, (255, 255, 255), 0.18 if unlit else 0.55), mix(col, (0, 0, 0), 0.45 if unlit else 0.25),
                      centre=(0.44, 0.40), power=0.9)
        im.paste(lens, (0, 0), circle_mask(big, big * 0.21, c, c))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.11, c - big * 0.14, c - big * 0.02, c - big * 0.06], fill=(255, 255, 255, 110 if unlit else 190))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def blank(w, h):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def rubber_pad(w, h, seed, radius=16, ridge=True):
    """A rubber pad seen from above: fine stipple, a raised lip along the top edge, soft shading."""
    big_w, big_h = w * 2, h * 2
    base = np.zeros((big_h, big_w, 3), np.float32) + np.array(RUBBER, np.float32)
    yy = np.linspace(0, 1, big_h, dtype=np.float32)[:, None]
    base += (6 - 12 * yy)[:, :, None]                                     # a little lighter at the top
    n = noise(big_w, big_h, seed, blur=0.7, amp=3.2)
    base += n[:, :, None]
    im = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    m = Image.new("L", (big_w, big_h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, big_w - 1, big_h - 1], radius=radius * 2, fill=255)
    out = Image.new("RGBA", (big_w, big_h), (0, 0, 0, 0))
    out.paste(im, (0, 0), m)
    d = ImageDraw.Draw(out, "RGBA")
    d.rounded_rectangle([1, 1, big_w - 2, big_h - 2], radius=radius * 2, outline=(76, 80, 86, 230), width=3)
    d.rounded_rectangle([5, 5, big_w - 6, big_h - 6], radius=radius * 2 - 4, outline=(18, 19, 22, 200), width=3)
    if ridge:
        d.line([(radius * 2, 8), (big_w - radius * 2, 8)], fill=(96, 100, 108, 150), width=3)
    return downsample(out, w, h)


def emboss_text(im, xy, text, fnt, track=2.0, anchor="mm", depth=1, outline=True):
    """Tone-on-tone moulded letters (outlined, like the logo moulded into the pedal's rubber)."""
    w, h = im.size
    m = Image.new("L", (w, h), 0)
    tracked(ImageDraw.Draw(m), xy, text, fnt, 255, track=track, anchor=anchor)
    emboss_mask(im, m, depth, outline)


def emboss_mask(im, m, depth=1, outline=True):
    if outline:
        edge = ImageChops.subtract(m.filter(ImageFilter.MaxFilter(5)), m.filter(ImageFilter.MinFilter(3)))
    else:
        edge = m
    dark = Image.new("RGBA", im.size, (8, 9, 11, 0))
    dark.putalpha(edge.point(lambda v: int(v * 0.85)))
    lite = Image.new("RGBA", im.size, (92, 96, 104, 0))
    lite.putalpha(ImageChops.offset(edge, -depth, -depth).point(lambda v: int(v * 0.55)))
    im.alpha_composite(lite)
    im.alpha_composite(dark)


def crate_mask(w, h, x, y, s):
    """Our record crate icon as a mask: a slatted crate with two record sleeves sticking out."""
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    d.rectangle([x + 2 * s, y + 6 * s, x + 30 * s, y + 12 * s], fill=255)               # sleeves
    d.rectangle([x + 6 * s, y + 2 * s, x + 26 * s, y + 8 * s], fill=255)
    d.rectangle([x, y + 11 * s, x + 32 * s, y + 32 * s], fill=255)                     # the crate
    for k in range(3):
        d.rectangle([x + 3 * s, y + (15 + k * 6) * s, x + 29 * s, y + (16.5 + k * 6) * s], fill=0)   # slats
    d.rounded_rectangle([x + 11 * s, y + 13 * s, x + 21 * s, y + 16 * s], radius=s, fill=0)          # hand hole
    return m


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def knob_cell_def(strip, size, frames):
    """Deck knob + value readout (the name is printed in the background between them)."""
    w, h = CELL_W, size + PILL_DY + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(VAL_COL), 19.0), "%d %d %d %d" % ((w - 118) // 2, size + PILL_DY - 1, 118, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def face_knob_def(strip, size, frames):
    children = [focus_child(size, size),
                entry("knob", "Knob", knob_filmstrip_data(strip, frames), "0 0 %d %d" % (size, size), "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000")


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


# ------------------------------------------------------------------------------------------------------------------
# Hardware: the pedal's maroon cylinder knobs, the lamp, the chrome footswitch
# ------------------------------------------------------------------------------------------------------------------
def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def adraw(im, fn):
    """Draw semi-transparent marks: onto a clear layer, then composited (ImageDraw on RGBA would overwrite the alpha)."""
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    fn(ImageDraw.Draw(lay))
    im.alpha_composite(lay)


def ell(d, cx, cy, rx, ry, **kw):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], **kw)


def hramp(big_w, big_h, x0, x1, stops):
    """A left-to-right colour ramp between x0 and x1 (held outside): stops = [(0..1, (r, g, b)), ...]."""
    x = np.clip((np.arange(big_w, dtype=np.float32) - x0) / max(1e-6, x1 - x0), 0, 1)
    ts = [s[0] for s in stops]
    cols = np.stack([np.interp(x, ts, [s[1][k] for s in stops]) for k in range(3)], -1)
    return Image.fromarray(np.clip(np.repeat(cols[None, :, :], big_h, 0), 0, 255).astype(np.uint8), "RGB").convert("RGBA")


KNOB_SQ = 0.75                    # how flat a circle on the face looks from where the photo stands
KNOB_HS = 0.78                    # the visible height of the knob's side, in cap radii
# across the maroon cylinder, left (lit) to right: the dark edge, a soft highlight band, the body, a faint rim light
MAROON_RAMP = [(0.0, (30, 5, 9)), (0.08, (64, 18, 22)), (0.20, (108, 50, 50)), (0.30, (78, 24, 28)), (0.46, (48, 9, 14)),
               (0.74, (30, 5, 9)), (0.92, (20, 3, 6)), (1.0, (50, 16, 20))]


def knob_base(big, cx, cy, R, hs, dual=False):
    """The knob without its pointer: an oxblood cylinder seen from above and in front (cx, cy = the centre of its top),
    a glossy top that mirrors a grey room, a fluted side and a flange at its foot; the GAIN knob (dual) stands on a
    second, wider step. Returns (shadow layer, body layer, flange radius, flange y). One light, from the top left."""
    ry = R * KNOB_SQ
    foot = cy + hs
    steps = [(R * 1.10, foot, R * 0.10)]                              # (radius, y of its top face, thickness)
    if dual:
        steps = [(R * 1.19, foot + R * 0.10, R * 0.10), (R * 1.08, foot - R * 0.02, R * 0.12)]
    Rf, fy, fth = steps[0]
    shadow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    ell(sd, cx + R * 0.10, fy + R * 0.16, Rf * 1.0, Rf * KNOB_SQ * 1.0, fill=(52, 24, 6, 150))    # the long soft shadow is baked in the face
    shadow = shadow.filter(ImageFilter.GaussianBlur(R * 0.09))
    tight = Image.new("RGBA", (big, big), (0, 0, 0, 0))               # the dark line right where the knob meets the face
    ell(ImageDraw.Draw(tight), cx + R * 0.05, fy + fth + R * 0.05, Rf * 1.02, Rf * KNOB_SQ * 1.02, fill=(40, 16, 4, 200))
    shadow.alpha_composite(tight.filter(ImageFilter.GaussianBlur(R * 0.05)))
    body = Image.new("RGBA", (big, big), (0, 0, 0, 0))

    def solid(Rr, y_top, y_bot, ramp):
        """An upright cylinder between two heights, painted with a left-to-right ramp."""
        m = Image.new("L", (big, big), 0)
        md = ImageDraw.Draw(m)
        md.rectangle([cx - Rr, y_top, cx + Rr, y_bot], fill=255)
        ell(md, cx, y_bot, Rr, Rr * KNOB_SQ, fill=255)
        ell(md, cx, y_top, Rr, Rr * KNOB_SQ, fill=255)
        body.paste(hramp(big, big, cx - Rr, cx + Rr, ramp), (0, 0), m)

    for (Rr, y_top, th) in steps:                                     # the flange(s): a thin disc, its top face a touch lighter
        solid(Rr, y_top, y_top + th, MAROON_RAMP)
        m = Image.new("L", (big, big), 0)
        ell(ImageDraw.Draw(m), cx, y_top, Rr, Rr * KNOB_SQ, fill=255)
        body.paste(hramp(big, big, cx - Rr, cx + Rr, [(0, (92, 34, 36)), (0.35, (70, 20, 24)), (1, (30, 5, 9))]), (0, 0), m)

        def rim(dd, Rr=Rr, y_top=y_top, th=th):
            box = [cx - Rr, y_top - Rr * KNOB_SQ, cx + Rr, y_top + Rr * KNOB_SQ]
            dd.arc(box, 8, 172, fill=(12, 2, 4, 255), width=max(1, int(SS * 0.7)))          # the front edge, dark
            dd.arc(box, 96, 170, fill=(214, 150, 140, 190), width=max(1, int(SS * 0.9)))    # lit where it faces the light
            dd.arc(box, 112, 132, fill=(255, 236, 226, 255), width=max(1, int(SS * 1.0)))   # the glint the photo shows
            dd.arc(box, 40, 58, fill=(200, 130, 124, 110), width=max(1, int(SS * 0.7)))
            lo = [cx - Rr, y_top + th - Rr * KNOB_SQ, cx + Rr, y_top + th + Rr * KNOB_SQ]
            dd.arc(lo, 10, 170, fill=(6, 1, 2, 255), width=max(1, int(SS * 0.9)))
        adraw(body, rim)
    solid(R, cy, foot, MAROON_RAMP)                                   # the cylinder itself

    def flutes(dd):                                                   # fine upright flutes round the side, below a smooth shoulder
        n = 34
        for k in range(n):
            a = math.pi * (k + 0.5) / n
            x = cx + R * math.cos(a)
            ytop = cy + ry * math.sin(a)
            lit = -math.cos(a)                                        # +1 at the left edge
            if k % 2:
                col = (0, 0, 0, 70)
            else:
                col = (255, 196, 186, int(10 + 46 * max(0.0, lit) ** 1.2))
            dd.line([(x, ytop + hs * 0.26), (x, ytop + hs * 0.985)], fill=col, width=max(1, int(SS * 0.75)))
        dd.arc([cx - R, foot - ry, cx + R, foot + ry], 6, 174, fill=(10, 2, 3, 255), width=max(1, int(SS * 1.0)))
    adraw(body, flutes)
    # the top: a glossy, slightly domed disc with a rounded shoulder; it mirrors a soft grey room, brightest up left
    tr = 0.92
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    u = (xx - cx) / (R * tr)
    v = (yy - cy) / (ry * tr)
    rr = np.sqrt(u * u + v * v)
    g = np.clip(0.62 - 0.26 * u - 0.34 * v, 0, 1) ** 0.85
    c_lo, c_hi = np.array((68, 32, 32), np.float32), np.array((134, 124, 114), np.float32)
    topc = c_lo + (c_hi - c_lo) * g[:, :, None]
    win = np.exp(-(((u + 0.26) / 0.50) ** 2 + ((v + 0.30) / 0.40) ** 2))          # the soft window in the reflection
    topc = topc + np.array((14, 14, 13), np.float32) * win[:, :, None]
    edge = smoothstep(0.80, 1.0, rr)[:, :, None]                                   # the shoulder rolls away into maroon
    topc = topc + (np.array((44, 8, 14), np.float32) - topc) * edge * 0.92
    d = ImageDraw.Draw(body)
    ell(d, cx, cy, R, ry, fill=(40, 7, 12, 255))
    tm = Image.new("L", (big, big), 0)
    ell(ImageDraw.Draw(tm), cx, cy, R * tr, ry * tr, fill=255)
    body.paste(Image.fromarray(np.clip(topc, 0, 255).astype(np.uint8), "RGB").convert("RGBA"), (0, 0), tm)

    def top_edges(dd):
        dd.arc([cx - R, cy - ry, cx + R, cy + ry], 178, 292, fill=(232, 190, 180, 120), width=max(1, int(SS * 0.9)))   # lit shoulder
        dd.arc([cx - R, cy - ry, cx + R, cy + ry], 20, 160, fill=(14, 2, 4, 210), width=max(1, int(SS * 0.9)))         # where the top turns down
        dd.arc([cx - R * 0.98, cy - ry * 0.98 + SS * 1.6, cx + R * 0.98, cy + ry * 0.98 + SS * 1.6], 70, 128,
               fill=(255, 226, 216, 150), width=max(1, int(SS * 0.8)))                                                   # the thin glint under the front edge
    adraw(body, top_edges)
    return shadow, body, Rf, fy


def hull(points):
    """Convex hull (monotone chain), for the pointer fin's silhouette."""
    pts = sorted(set((round(x, 2), round(y, 2)) for x, y in points))

    def half(seq):
        out = []
        for q in seq:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (q[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(q)
        return out[:-1]
    return half(pts) + half(pts[::-1])


def knob_frame(base, big, cx, cy, R, hs, ang):
    """One film strip frame: the pointer wedge on the flange at clock angle ang (0 = away from us), and a fine cream
    dash on the top so the setting still reads when the wedge is round the back."""
    shadow, body, Rf, fy = base
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    im.alpha_composite(shadow)
    ry = R * KNOB_SQ
    a = math.radians(ang)
    sx, sy = math.sin(a), -math.cos(a)             # direction on the face (screen up = away from the viewer)
    behind = sy < -0.10

    def wedge(layer):
        wl = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(wl)

        def pt(rad, dang, lift=0.0):
            aa = a + dang
            return (cx + math.sin(aa) * rad, fy - math.cos(aa) * rad * KNOB_SQ - lift)

        tip_r = Rf + R * 0.42
        up_ = R * 0.30                                                                # the fin stands this tall on the flange
        foot = [pt(R * 0.86, -0.34), pt(Rf * 1.03, -0.22), pt(tip_r, 0.0), pt(Rf * 1.03, 0.22), pt(R * 0.86, 0.34)]
        low = [(x, y + R * 0.10) for (x, y) in foot]
        top = [pt(R * 0.86, -0.30, up_), pt(Rf * 1.0, -0.18, up_), pt(tip_r - R * 0.10, 0.0, up_ * 0.72), pt(Rf * 1.0, 0.18, up_), pt(R * 0.86, 0.30, up_)]
        d.polygon(hull(low + top), fill=(26, 4, 8, 255))                              # its sides, in shade
        lit_side = [foot[0], foot[1], foot[2], top[2], top[1], top[0]] if sx > -0.2 else [foot[4], foot[3], foot[2], top[2], top[3], top[4]]
        d.polygon(lit_side, fill=(64, 16, 22, 255) if sx > -0.2 else (96, 36, 38, 255))
        d.polygon(top, fill=(98, 38, 40, 255))                                        # its top face
        d.line([top[0], top[1], top[2]], fill=(226, 170, 160, 235), width=max(1, int(SS * 0.9)), joint="curve")
        d.line([top[2], top[3], top[4]], fill=(140, 76, 74, 210), width=max(1, int(SS * 0.7)), joint="curve")
        d.line([top[2], foot[2]], fill=(236, 190, 180, 200), width=max(1, int(SS * 0.8)))
        d.line([pt(R * 0.92, 0.0, up_), pt(tip_r - R * 0.16, 0.0, up_ * 0.76)], fill=(250, 232, 220, 235), width=max(1, int(SS * 0.9)))
        layer.alpha_composite(wl)

    if behind:
        wedge(im)
    im.alpha_composite(body)
    if not behind:
        wedge(im)
    p0 = (cx + sx * R * 0.36, cy + sy * ry * 0.36)
    p1 = (cx + sx * R * 0.80, cy + sy * ry * 0.80)

    def dash(dd):
        dd.line([(p0[0] + SS * 0.5, p0[1] + SS * 0.5), (p1[0] + SS * 0.5, p1[1] + SS * 0.5)], fill=(30, 4, 8, 120), width=max(1, int(SS * 1.7)))
        dd.line([p0, p1], fill=(250, 236, 222, 235), width=max(1, int(SS * 1.5)))
    adraw(im, dash)
    return im


def face_knob_strip(frames, start, sweep, dual):
    big = KSTRIP * SS
    cx, cy = big / 2, KCY * SS
    R = KNOB_R * SS
    hs = R * KNOB_HS
    base = knob_base(big, cx, cy, R, hs, dual)
    strip = Image.new("RGBA", (KSTRIP, KSTRIP * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / max(1, frames - 1)
        strip.paste(downsample(knob_frame(base, big, cx, cy, R, hs, start + sweep * v), KSTRIP, KSTRIP), (0, fi * KSTRIP))
    return strip


def deck_knob_strip(r, frames, start, sweep, pad=6):
    """The deck's knob: the same oxblood knob seen from straight above: fluted skirt, the glossy grey-brown top, a cream
    pointer line."""
    size = 2 * (r + pad)
    big = size * SS
    c = big / 2
    R = r * SS
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - R * 0.98 + R * 0.10, c - R * 0.98 + R * 0.16, c + R * 0.98 + R * 0.10, c + R * 0.98 + R * 0.16], fill=(0, 0, 0, 170))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(R * 0.10)))
    skirt = linear(big, big, (112, 44, 46), (20, 4, 8), 55)
    base.paste(skirt, (0, 0), circle_mask(big, R, c, c))

    def ridges(d):
        for k in range(48):
            a = 2 * math.pi * (k + 0.5) / 48
            lit = math.cos(a + 2.35)
            col = (236, 168, 160, int(26 + 84 * max(0, lit))) if lit > -0.2 else (0, 0, 0, 110)
            d.line([(c + math.cos(a) * R * 0.80, c + math.sin(a) * R * 0.80), (c + math.cos(a) * R * 0.985, c + math.sin(a) * R * 0.985)], fill=col, width=max(1, int(SS * 0.8)))
        d.ellipse([c - R, c - R, c + R, c + R], outline=(120, 56, 58, 200), width=max(1, int(SS * 0.8)))
    adraw(base, ridges)
    tr = R * 0.78
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    u, v = (xx - c) / tr, (yy - c) / tr
    rr = np.sqrt(u * u + v * v)
    g = np.clip(0.54 - 0.36 * u - 0.40 * v, 0, 1) ** 0.9
    c_lo, c_hi = np.array((62, 26, 28), np.float32), np.array((156, 144, 134), np.float32)
    topc = c_lo + (c_hi - c_lo) * g[:, :, None]
    topc = topc + (np.array((40, 8, 14), np.float32) - topc) * smoothstep(0.74, 1.0, rr)[:, :, None] * 0.9
    base.paste(Image.fromarray(np.clip(topc, 0, 255).astype(np.uint8), "RGB").convert("RGBA"), (0, 0), circle_mask(big, tr, c, c))
    adraw(base, lambda d: (d.ellipse([c - tr, c - tr, c + tr, c + tr], outline=(24, 4, 8, 255), width=max(1, int(SS * 0.9))),
                           d.arc([c - tr + SS * 2, c - tr + SS * 2, c + tr - SS * 2, c + tr - SS * 2], 195, 285, fill=(255, 238, 230, 90), width=SS)))
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v_ = fi / max(1, frames - 1)
        im = base.copy()
        a = math.radians(start + sweep * v_ - 90)
        ux, uy = math.cos(a), math.sin(a)

        def ptr(dd):
            dd.line([(c + ux * tr * 0.30 + SS, c + uy * tr * 0.30 + SS), (c + ux * tr * 0.92 + SS, c + uy * tr * 0.92 + SS)], fill=(20, 2, 6, 150), width=int(SS * 3.0))
            dd.line([(c + ux * tr * 0.30, c + uy * tr * 0.30), (c + ux * tr * 0.92, c + uy * tr * 0.92)], fill=(250, 236, 220, 255), width=int(SS * 2.8))
            dd.ellipse([c + ux * tr * 0.92 - SS * 1.4, c + uy * tr * 0.92 - SS * 1.4, c + ux * tr * 0.92 + SS * 1.4, c + uy * tr * 0.92 + SS * 1.4], fill=(250, 236, 220, 255))
        adraw(im, ptr)
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


FS_SQ = 0.60                      # the footswitch sits nearer the camera: its circles look flatter
CHROME = [(0.0, (58, 52, 48)), (0.08, (112, 106, 100)), (0.19, (214, 210, 200)), (0.31, (248, 246, 238)), (0.43, (176, 172, 164)),
          (0.56, (98, 92, 86)), (0.76, (60, 52, 46)), (0.91, (146, 126, 104)), (1.0, (84, 72, 62))]


def chrome_footswitch(im, cx, cy):
    """The photo's footswitch: a knurled washer, a short threaded collar and a tall chrome button with a domed top,
    seen from above and in front (cx, cy = the centre of the washer on the face). Chrome has its dark and bright bands."""
    S = 4
    sz = 128
    big = Image.new("RGBA", (sz * S, sz * S), (0, 0, 0, 0))
    c = sz * S / 2
    by = c + 26 * S                                                    # the washer's centre inside the tile
    wr, cr, br = 20.5 * S, 14.6 * S, 12.2 * S                          # washer, collar, button radii
    ch, bh = 5.0 * S, 24.0 * S                                         # collar and button heights

    def cyl(Rr, y_top, y_bot, ramp):
        m = Image.new("L", big.size, 0)
        md = ImageDraw.Draw(m)
        md.rectangle([c - Rr, y_top, c + Rr, y_bot], fill=255)
        ell(md, c, y_bot, Rr, Rr * FS_SQ, fill=255)
        ell(md, c, y_top, Rr, Rr * FS_SQ, fill=255)
        big.paste(hramp(sz * S, sz * S, c - Rr, c + Rr, ramp), (0, 0), m)

    # the washer: a thin knurled disc lying on the face
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    ell(ImageDraw.Draw(sh), c + 2.5 * S, by + 3.0 * S, wr * 1.04, wr * FS_SQ * 1.06, fill=(46, 22, 6, 210))
    big.alpha_composite(sh.filter(ImageFilter.GaussianBlur(1.6 * S)))
    cyl(wr, by, by + 1.6 * S, [(0, (120, 118, 116)), (0.3, (200, 198, 194)), (1, (70, 66, 64))])
    wm = Image.new("L", big.size, 0)
    ell(ImageDraw.Draw(wm), c, by, wr, wr * FS_SQ, fill=255)
    big.paste(linear(sz * S, sz * S, (232, 228, 220), (92, 86, 82), 58).convert("RGBA"), (0, 0), wm)

    def teeth(dd):
        n = 40
        for k in range(n):
            a = 2 * math.pi * k / n
            lit = math.cos(a + 2.3)
            col = (255, 255, 255, 190) if (k % 2 == 0 and lit > -0.3) else (30, 26, 24, 200)
            dd.line([(c + math.cos(a) * wr * 0.76, by + math.sin(a) * wr * FS_SQ * 0.76),
                     (c + math.cos(a) * wr * 1.0, by + math.sin(a) * wr * FS_SQ * 1.0)], fill=col, width=max(1, int(S * 0.9)))
        dd.ellipse([c - wr, by - wr * FS_SQ, c + wr, by + wr * FS_SQ], outline=(60, 56, 54, 255), width=max(1, int(S * 0.7)))
        dd.ellipse([c - wr * 0.76, by - wr * FS_SQ * 0.76, c + wr * 0.76, by + wr * FS_SQ * 0.76], outline=(70, 66, 64, 200), width=max(1, int(S * 0.6)))
        dd.ellipse([c - cr * 1.05, by - cr * FS_SQ * 1.05 + S, c + cr * 1.05, by + cr * FS_SQ * 1.05 + S], fill=(30, 26, 24, 150))
    adraw(big, teeth)
    # the threaded collar
    cyl(cr, by - ch, by, [(0, (70, 66, 64)), (0.18, (206, 204, 198)), (0.36, (236, 234, 230)), (0.6, (120, 116, 112)), (1, (64, 58, 54))])

    def threads(dd):
        for k in range(3):
            y = by - ch * (k + 0.5) / 3
            dd.arc([c - cr, y - cr * FS_SQ, c + cr, y + cr * FS_SQ], 4, 176, fill=(40, 36, 34, 200), width=max(1, int(S * 0.6)))
            dd.arc([c - cr, y - cr * FS_SQ + S * 0.7, c + cr, y + cr * FS_SQ + S * 0.7], 100, 170, fill=(255, 255, 255, 150), width=max(1, int(S * 0.5)))
        dd.ellipse([c - br * 1.04, by - ch - br * FS_SQ * 1.04 + S * 0.6, c + br * 1.04, by - ch + br * FS_SQ * 1.04 + S * 0.6], fill=(28, 24, 22, 170))
    adraw(big, threads)
    # the button: a tall chrome cylinder; it mirrors the gold face low down
    y_top, y_bot = by - ch - bh, by - ch
    cyl(br, y_top, y_bot, CHROME)
    yy, xx = np.mgrid[0:sz * S, 0:sz * S].astype(np.float32)
    warm = np.clip((yy - (y_bot - bh * 0.42)) / (bh * 0.42 + br * FS_SQ), 0, 1) ** 1.3
    wl = np.zeros((sz * S, sz * S, 4), np.uint8)
    wl[:, :, 0], wl[:, :, 1], wl[:, :, 2] = 178, 122, 62
    wl[:, :, 3] = (warm * 150).astype(np.uint8)
    wl_im = Image.fromarray(wl, "RGBA")
    cm = Image.new("L", big.size, 0)
    cmd = ImageDraw.Draw(cm)
    cmd.rectangle([c - br, y_top, c + br, y_bot], fill=255)
    ell(cmd, c, y_bot, br, br * FS_SQ, fill=255)
    wl_im.putalpha(ImageChops.multiply(wl_im.getchannel("A"), cm))
    big.alpha_composite(wl_im)

    def button_edges(dd):
        dd.arc([c - br, y_bot - br * FS_SQ, c + br, y_bot + br * FS_SQ], 6, 174, fill=(30, 26, 24, 230), width=max(1, int(S * 0.8)))
        dd.line([(c - br, y_top), (c - br, y_bot)], fill=(40, 36, 34, 200), width=max(1, int(S * 0.5)))
        dd.line([(c + br, y_top), (c + br, y_bot)], fill=(40, 36, 34, 200), width=max(1, int(S * 0.5)))
    adraw(big, button_edges)
    # its top: a low dome, bright, with a bevel ring
    u = (xx - c) / br
    v = (yy - y_top) / (br * FS_SQ)
    rr = np.sqrt(u * u + v * v)
    g = np.clip(0.60 - 0.30 * u - 0.36 * v, 0, 1)
    topc = np.array((164, 156, 142), np.float32) + (np.array((246, 242, 230), np.float32) - np.array((164, 156, 142), np.float32)) * g[:, :, None]
    topc = topc + (np.array((132, 126, 118), np.float32) - topc) * smoothstep(0.80, 1.0, rr)[:, :, None] * 0.8
    tm = Image.new("L", big.size, 0)
    ell(ImageDraw.Draw(tm), c, y_top, br, br * FS_SQ, fill=255)
    big.paste(Image.fromarray(np.clip(topc, 0, 255).astype(np.uint8), "RGB").convert("RGBA"), (0, 0), tm)

    def top_edges(dd):
        dd.ellipse([c - br, y_top - br * FS_SQ, c + br, y_top + br * FS_SQ], outline=(96, 90, 84, 255), width=max(1, int(S * 0.6)))
        dd.arc([c - br * 0.86, y_top - br * FS_SQ * 0.86, c + br * 0.86, y_top + br * FS_SQ * 0.86], 185, 290, fill=(255, 255, 255, 200), width=max(1, int(S * 0.7)))
        dd.arc([c - br, y_top - br * FS_SQ + S * 1.2, c + br, y_top + br * FS_SQ + S * 1.2], 60, 120, fill=(255, 255, 255, 170), width=max(1, int(S * 0.7)))
    adraw(big, top_edges)
    im.alpha_composite(downsample(big, sz, sz), (int(round(cx - sz / 2)), int(round(cy - sz / 2 - 26))))


def bez(p0, p1, p2, p3, n=28):
    out = []
    for i in range(n + 1):
        t = i / n
        out.append(((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
                    (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1]))
    return out


def engraved_horse(im, x0, y0, scale):
    """Our engraving, where the maker's engraved picture sits: a rocking horse with a record crate strapped to its back.
    Fine single lines and engraver's hatching, cut into the paint (a dark line with a lit lower edge)."""
    S = 4
    w, h = int(222 * scale), int(176 * scale)
    lay = Image.new("L", (w * S, h * S), 0)
    d = ImageDraw.Draw(lay)
    k = scale * S

    def line(pts, wd=1.05):
        d.line([((px + 4) * k, py * k) for (px, py) in pts], fill=255, width=max(1, int(round(wd * S))), joint="curve")

    def hatch(pts_a, pts_b, n, wd=0.6, skew=0.0):
        """n short strokes between two curves (shading)."""
        for i in range(n):
            t = (i + 0.5) / n
            a = pts_a[int(t * (len(pts_a) - 1))]
            b = pts_b[min(len(pts_b) - 1, int((t + skew) * (len(pts_b) - 1)))]
            line([a, b], wd)

    # the body: back, rump, belly, chest
    back = bez((128, 60), (110, 66), (90, 66), (70, 62))
    rump = bez((70, 62), (50, 62), (46, 84), (58, 98))
    belly = bez((58, 98), (84, 110), (116, 110), (138, 98))
    chest = bez((138, 98), (152, 90), (154, 74), (148, 62))
    for part in (back, rump, belly, chest):
        line(part, 1.2)
    hatch(belly[3:-3], bez((66, 92), (86, 102), (114, 102), (132, 92))[3:-3], 10, 0.6, 0.04)      # the shaded belly
    hatch(bez((52, 72), (49, 80), (51, 88), (57, 94)), bez((60, 70), (57, 78), (59, 86), (64, 91)), 5, 0.6)   # the rump
    # the neck (thick, arched) and the head
    crest = bez((128, 60), (130, 40), (142, 22), (158, 16))
    throat = bez((148, 62), (158, 58), (164, 50), (166, 42))
    line(crest, 1.2)
    line(throat, 1.2)
    line([(158, 16), (160, 3), (167, 13)], 1.1)                                       # the ear
    line(bez((167, 13), (180, 16), (192, 30), (198, 42)), 1.2)                        # forehead to nose
    line(bez((198, 42), (201, 50), (194, 55), (187, 53)), 1.2)                        # the muzzle
    line(bez((187, 53), (178, 52), (170, 48), (166, 42)), 1.2)                        # the jaw
    d.ellipse([175.4 * k, 21.4 * k, 180.6 * k, 26.6 * k], fill=255)                   # the eye
    d.ellipse([196.6 * k, 42.6 * k, 199.6 * k, 45.6 * k], fill=255)                   # the nostril
    line(bez((169, 15), (178, 28), (180, 40), (177, 51)), 0.7)                        # the bridle
    line([(181, 33), (196, 39)], 0.7)
    for i in range(7):                                                                # the mane: strokes off the crest
        t = 0.08 + 0.84 * i / 6.0
        px_, py_ = crest[int(t * (len(crest) - 1))]
        line(bez((px_, py_), (px_ - 5, py_ + 1), (px_ - 10, py_ + 6), (px_ - 12, py_ + 13)), 0.75)
    hatch(bez((150, 66), (157, 60), (161, 54), (163, 48)), bez((144, 60), (150, 52), (154, 46), (157, 40)), 5, 0.6)   # under the neck
    # four straight, splayed legs, each a tapering pair of lines with a hoof
    for (xa, ya, xb, yb) in ((128, 104, 150, 146), (138, 101, 168, 142), (78, 106, 58, 147), (68, 102, 40, 144)):
        line([(xa - 4.6, ya), (xb - 3.0, yb)], 1.1)
        line([(xa + 4.6, ya - 1), (xb + 3.2, yb)], 1.1)
        d.rectangle([(xb - 0.4) * k, yb * k, (xb + 8.8) * k, (yb + 4.6) * k], fill=255)
    # the tail
    line(bez((52, 70), (28, 64), (18, 98), (30, 120)), 1.15)
    line(bez((54, 77), (36, 74), (29, 100), (37, 116)), 0.75)
    line(bez((53, 84), (43, 84), (38, 100), (43, 111)), 0.65)
    # the rocker: two bows with their ties, turned-up ends
    top_bow = bez((6, 140), (60, 160), (152, 160), (208, 136))
    low_bow = bez((8, 147), (60, 167), (152, 167), (207, 143))
    line(top_bow, 1.3)
    line(low_bow, 0.9)
    hatch(top_bow[1:-1], low_bow[1:-1], 15, 0.6)
    line(bez((6, 140), (-1, 136), (1, 127), (8, 129)), 1.0)
    line(bez((208, 136), (213, 132), (211, 123), (205, 125)), 1.0)
    # the record crate strapped to its back, two sleeves and a record standing in it
    line([(80, 41), (122, 39), (123, 63), (81, 65), (80, 41)], 1.2)
    for yy_ in (49, 57):
        line([(81, yy_ + 0.5), (122.4, yy_ - 1.4)], 0.75)
    line([(86, 41), (90, 23), (106, 21), (104, 40)], 1.0)
    line([(103, 40), (109, 27), (120, 28), (117, 39)], 1.0)
    d.arc([94.0 * k, 26.0 * k, 116.0 * k, 48.0 * k], 198, 334, fill=255, width=max(1, int(0.8 * S)))    # the record's edge
    line(bez((98, 65), (96, 78), (97, 94), (100, 108)), 0.85)                         # the girth strap
    line(bez((105, 65), (103, 78), (104, 94), (107, 108)), 0.85)
    lay = lay.resize((w, h), Image.LANCZOS)
    hi = Image.new("RGBA", (w, h), (255, 226, 176, 0))
    hi.putalpha(lay.point(lambda v_: int(v_ * 0.34)))
    lo = Image.new("RGBA", (w, h), INK + (0,))
    lo.putalpha(lay.point(lambda v_: int(min(255, v_ * 0.96))))
    im.alpha_composite(hi, (x0 + 1, y0 + 1))
    im.alpha_composite(lo, (x0, y0))


def sand(w, h, seed, fine=3.4, mottle=1.0):
    """The paint's texture at screen size: fine sand, soft mottling at three sizes, faint sideways brushing and a few
    darker and paler specks. Returns a float field around 0 (about +-12)."""
    n = noise(w, h, seed, blur=0.0, amp=fine * 0.8)
    n += noise(w, h, seed + 1, blur=0.7, amp=fine * 1.6)
    n += noise(w, h, seed + 2, blur=3.0, amp=3.4 * mottle)
    n += noise(w, h, seed + 3, blur=9.0, amp=8.0 * mottle)
    n += noise(w, h, seed + 4, blur=26.0, amp=13.0 * mottle)
    rng = np.random.default_rng(seed + 5)
    st = rng.normal(0, 1, (h, max(2, w // 14))).astype(np.float32)                   # sideways brushing
    st = np.asarray(Image.fromarray(st, "F").resize((w, h), Image.BILINEAR), np.float32)
    n += st * 0.4 * mottle
    r = rng.random((h, w))
    n += np.where(r > 0.9955, rng.uniform(-22, -8, (h, w)), 0).astype(np.float32)    # dark specks (grit in the paint)
    n += np.where(r < 0.0030, rng.uniform(6, 14, (h, w)), 0).astype(np.float32)      # pale specks
    return n


def gold_texture(w, h, seed=7, bevel=7):
    """The box's sandy gold paint as a plain rectangle (the frames of the deck and THE HUMP): the same paint as the
    pedal, a soft diagonal gradient, bevelled edges."""
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(0, 1, w, dtype=np.float32)[None, :]
    t = np.clip(xx * 0.5 + yy * 0.7, 0, 1.2)[:, :, None]
    c0, c1 = np.array((218, 164, 100), np.float32), np.array((184, 128, 64), np.float32)
    base = c0 + (c1 - c0) * t
    base = base * (1 + sand(w, h, seed, mottle=0.7) / 210.0)[:, :, None]
    edge = np.minimum(np.minimum(xx * w, (1 - xx) * w), np.minimum(yy * h, (1 - yy) * h))
    bev = np.clip(1 - edge / bevel, 0, 1) ** 1.4
    base = base + (np.array(GOLD_HI, np.float32) - base) * (bev[:, :, None] * 0.45)
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


def serif_print(im, xy, text, size, track=2.4, anchor="mm", stretch=1.14, ink=INK, alpha=0.93, seed=5):
    """The pedal's print: spaced serif capitals, a little wide (the real lettering is a wide engraver's roman), one ink,
    with the faint unevenness of screen print on a sandy paint. Returns the word's left and right edge."""
    S = 4
    fnt = font(FONT_SERIF, size * S)
    tmp = ImageDraw.Draw(Image.new("L", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * S * (len(text) - 1)
    asc, desc = fnt.getmetrics()
    m = Image.new("L", (int(total) + 8 * S, asc + desc + 4 * S), 0)
    md = ImageDraw.Draw(m)
    x = 4 * S
    for ch, w_ in zip(text, widths):
        md.text((x, 2 * S), ch, font=fnt, fill=255)
        x += w_ + track * S
    m = m.crop(m.getbbox())
    tw, th = max(1, int(round(m.width * stretch / S))), max(1, int(round(m.height / S)))
    m = m.resize((tw, th), Image.LANCZOS)
    wear = np.clip(1.0 + noise(tw, th, seed, blur=0.6, amp=0.10), 0.72, 1.0)
    a = (np.asarray(m, np.float32) * alpha * wear).astype(np.uint8)
    lay = Image.new("RGBA", (tw, th), tuple(ink) + (0,))
    lay.putalpha(Image.fromarray(a, "L"))
    x0 = xy[0] - tw / 2 if anchor[0] == "m" else (xy[0] - tw if anchor[0] == "r" else xy[0])
    y0 = xy[1] - th / 2
    im.alpha_composite(lay, (int(round(x0)), int(round(y0))))
    return int(round(x0)), int(round(x0)) + tw


# the casting, in photo coordinates (the photo's own perspective: the plate is wider at the front)
PLATE_BACK, PLATE_FRONT = 45.0, 544.0
BASE_BOT = 668.0
SLOPE_L, SLOPE_R = 22.0, 30.0     # how wide the drafted sides look from here


def plate_left(py):
    return 86.0 - 0.1558 * (py - 45.0)


def plate_right(py):
    return 878.0 + 0.1263 * (py - 45.0)


def gauss(x, mu, sig):
    return np.exp(-((x - mu) / sig) ** 2)


def lerp_c(base, col, t):
    return base + (np.array(col, np.float32) - base) * t


def draw_pedal(im):
    """The box as the photo shows it: a drafted gold top plate (lit left slope, shaded right slope, a bright back edge)
    standing proud of a dark base, whose recessed panel has one lit ledge. Then the print, our engraving and the
    footswitch. Knobs and the lamp are film strips, laid on by the MPC."""
    SSP = 3
    bx0, by0 = int(T(-11, 20)[0]), int(T(-11, 20)[1])
    bx1, by1 = int(T(978, 708)[0]) + 2, int(T(978, 708)[1]) + 2
    wd, hd = bx1 - bx0, by1 - by0
    w, h = wd * SSP, hd * SSP
    jj, ii = np.mgrid[0:h, 0:w].astype(np.float32)
    px = (bx0 + (ii + 0.5) / SSP - PX0) / PS + PH0[0]
    py = (by0 + (jj + 0.5) / SSP - PY0) / PS + PH0[1]
    xl, xr = plate_left(py), plate_right(py)

    def rounded(mask, rad_photo):
        rad = rad_photo * PS * SSP
        return Image.fromarray((mask * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(rad)).point(lambda v_: 255 if v_ > 128 else 0)

    def up(field):                                                    # a screen-size field onto the supersampled grid
        return np.repeat(np.repeat(field, SSP, 0), SSP, 1)[:h, :w]

    plate_raw = ((py >= PLATE_BACK) & (py <= PLATE_FRONT) & (px >= xl) & (px <= xr)).astype(np.float32)
    half = Image.fromarray(((py < 300) * 255).astype(np.uint8), "L")                # round back corners, tighter front corners
    plate_m = Image.composite(rounded(plate_raw, 30), rounded(plate_raw, 13), half)
    base_m = rounded(((py > PLATE_FRONT - 30) & (py <= BASE_BOT) & (px >= 15 + (py - 544) * 0.04) & (px <= 936 - (py - 544) * 0.04)).astype(np.float32), 12)
    tex = up(sand(wd + 1, hd + 1, 91, fine=2.9))
    tex2 = up(sand(wd + 1, hd + 1, 131, fine=2.0, mottle=0.5))

    # ---- the front of the casting: the same gold, in the shade of the top (the photo's exposure leaves it nearly black;
    #      with the shadows lifted it is one gold piece: a groove under the top edge, then the front panel standing a
    #      little proud between two flanks, its top chamfer catching the light)
    v_b = np.clip((py - PLATE_FRONT) / (BASE_BOT - PLATE_FRONT), 0, 1)[:, :, None]
    u_b = np.clip((px - 22) / 909.0, 0, 1)[:, :, None]
    base_c = np.array((128, 78, 24), np.float32) + (np.array((84, 46, 11), np.float32) - np.array((128, 78, 24), np.float32)) * v_b
    base_c = base_c * (1.10 - 0.24 * u_b)                                          # the left end catches a little more light
    in_x = smoothstep(84, 92, px) * (1 - smoothstep(856, 864, px))                  # the front panel, across
    panel = (in_x * smoothstep(566, 572, py) * (1 - smoothstep(662, 668, py)))[:, :, None]
    panel_c = (np.array((104, 60, 16), np.float32) + (np.array((72, 38, 8), np.float32) - np.array((104, 60, 16), np.float32)) * v_b) * (1.08 - 0.20 * u_b)
    base_c = base_c + (panel_c - base_c) * panel
    ledge = (in_x * smoothstep(569, 574, py) * (1 - smoothstep(590, 600, py)))[:, :, None]
    lg = np.clip((py - 572) / 26.0, 0, 1)[:, :, None]
    ledge_c = np.array((182, 120, 48), np.float32) + (np.array((132, 78, 22), np.float32) - np.array((182, 120, 48), np.float32)) * lg
    ledge_c = ledge_c * (1.06 - 0.16 * u_b)
    base_c = base_c + (ledge_c - base_c) * ledge
    base_c = lerp_c(base_c, (236, 180, 110), (in_x * gauss(py, 573.0, 1.5))[:, :, None] * 0.50)   # the chamfer's lit edge
    base_c = lerp_c(base_c, (52, 24, 4), (in_x * gauss(py, 601.0, 3.2))[:, :, None] * 0.42)      # the soft turn under it
    side_y = smoothstep(572, 580, py) * (1 - smoothstep(660, 668, py))
    base_c = lerp_c(base_c, (196, 132, 58), (gauss(px, 89.0, 2.4) * side_y)[:, :, None] * 0.42)  # the panel's lit left edge
    base_c = lerp_c(base_c, (40, 18, 3), (gauss(px, 861.0, 2.6) * side_y)[:, :, None] * 0.55)    # its shaded right edge
    base_c = lerp_c(base_c, (34, 14, 2), np.clip(1 - (py - PLATE_FRONT) / 27.0, 0, 1)[:, :, None] ** 0.9 * 0.92)   # the groove under the top
    base_c = lerp_c(base_c, (46, 22, 4), smoothstep(658, 668, py)[:, :, None] * 0.6)                 # where it meets the floor
    base_c = base_c * (1 + tex2 / 150.0)[:, :, None]
    edge_b = np.asarray(base_m.filter(ImageFilter.GaussianBlur(PS * SSP * 4)), np.float32) / 255.0
    base_c = base_c * (0.62 + 0.38 * np.clip(edge_b * 1.8, 0, 1))[:, :, None]

    # ---- the top plate
    u = np.clip((px - xl) / (xr - xl), 0, 1)
    v = np.clip((py - PLATE_BACK) / (PLATE_FRONT - PLATE_BACK), 0, 1)
    t = np.clip(0.80 * u + 0.20 * v, 0, 1)[:, :, None]
    c_a, c_b = np.array((232, 172, 92), np.float32), np.array((204, 140, 56), np.float32)
    top_c = c_a + (c_b - c_a) * t
    top_c = lerp_c(top_c, (250, 206, 138), gauss(u + 0.22 * v, 0.34, 0.24)[:, :, None] * 0.16)     # the satin sheen of sanded metal
    top_c = top_c * (1 + tex / 175.0)[:, :, None]
    top_c[:, :, 2] -= tex * 0.10                                                   # the mottle is warm where it is dark
    # gentle wear: a few broad, faint smudges where hands and feet go
    rng = np.random.default_rng(417)
    smudge = np.zeros((h, w), np.float32)
    for _ in range(9):
        sx_, sy_ = rng.uniform(120, 860), rng.uniform(150, 530)
        rx_, ry_ = rng.uniform(26, 70), rng.uniform(14, 34)
        smudge += np.exp(-(((px - sx_) / rx_) ** 2 + ((py - sy_) / ry_) ** 2)) * rng.uniform(0.25, 0.7)
    top_c = lerp_c(top_c, (158, 104, 50), np.clip(smudge, 0, 1)[:, :, None] * 0.10)
    s_l = px - xl
    s_r = xr - px
    left = (1 - smoothstep(SLOPE_L - 2, SLOPE_L + 2, s_l))[:, :, None]              # the lit left slope: a narrow, paler strip
    top_c = lerp_c(top_c, (236, 188, 126), left * 0.62)
    top_c = lerp_c(top_c, (160, 106, 50), gauss(s_l, SLOPE_L, 2.4)[:, :, None] * 0.32)        # the seam where it bends
    top_c = lerp_c(top_c, GOLD_HI, gauss(s_l, SLOPE_L + 7.0, 4.5)[:, :, None] * 0.30)         # the lit ridge beside it
    right = (1 - smoothstep(SLOPE_R - 2, SLOPE_R + 2, s_r))
    rg = np.clip(1 - s_r / SLOPE_R, 0, 1)[:, :, None]
    slope_c = (np.array((154, 98, 48), np.float32) + (np.array((116, 70, 32), np.float32) - np.array((154, 98, 48), np.float32)) * rg) * (1 + tex / 260.0)[:, :, None]
    top_c = top_c + (slope_c - top_c) * right[:, :, None]
    top_c = lerp_c(top_c, (108, 62, 24), gauss(s_r, SLOPE_R, 2.6)[:, :, None] * 0.55)
    top_c = lerp_c(top_c, (255, 234, 200), (gauss(py, PLATE_BACK + 5.0, 3.2) * (1 - u) ** 1.6)[:, :, None] * 0.80)   # the bright back edge
    top_c = lerp_c(top_c, (246, 200, 136), (gauss(py, PLATE_FRONT - 15.0, 7.0) * (1 - u) ** 1.2)[:, :, None] * 0.30)  # the front edge rolls over
    top_c = lerp_c(top_c, (150, 92, 38), smoothstep(PLATE_FRONT - 9, PLATE_FRONT, py)[:, :, None] * 0.62)   # and turns under
    edge_d = np.asarray(plate_m.filter(ImageFilter.GaussianBlur(PS * SSP * 4)), np.float32) / 255.0
    top_c = top_c * (0.80 + 0.20 * np.clip(edge_d * 1.8, 0, 1))[:, :, None]

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    union = ImageChops.lighter(plate_m, base_m)
    out.paste(Image.fromarray(np.clip(base_c, 0, 255).astype(np.uint8), "RGB").convert("RGBA"), (0, 0), base_m)
    out.paste(Image.fromarray(np.clip(top_c, 0, 255).astype(np.uint8), "RGB").convert("RGBA"), (0, 0), plate_m)
    out = out.resize((wd, hd), Image.LANCZOS)
    im.alpha_composite(out, (bx0, by0))

    # ---- shadows the hardware throws on the face (light from the top left), kept inside the plate
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    for nm, (cx, cy) in KNOB_C.items():
        fy_ = cy + KNOB_R * KNOB_HS
        sd.ellipse([cx - 24 + 22, fy_ - 12 + 18, cx + 36 + 24, fy_ + 28 + 20], fill=(92, 48, 12, 96))
    fx_, fy_ = FS_C
    sd.polygon([(fx_ - 12, fy_ + 2), (fx_ + 14, fy_ - 6), (fx_ + 50, fy_ + 20), (fx_ + 34, fy_ + 34)], fill=(88, 46, 12, 105))
    sh = sh.filter(ImageFilter.GaussianBlur(9))
    pm = plate_m.resize((wd, hd), Image.LANCZOS)
    clip = Image.new("L", im.size, 0)
    clip.paste(pm, (bx0, by0))
    sh.putalpha(ImageChops.multiply(sh.getchannel("A"), clip))
    im.alpha_composite(sh)

    # ---- the spaced serif print, one ink: control names, then the two names at the foot
    for nm, txt in (("Gain", "GAIN"), ("Treble", "TREBLE"), ("Output", "OUTPUT")):
        serif_print(im, (KNOB_C[nm][0] + (2 if nm == "Gain" else 0), LABEL_Y), txt, 15, track=2.2, stretch=1.10, seed=P[nm])
    # the real pedal's two names sit left and right of the footswitch; our long one only fits on the left (see DESIGN.md)
    name_y = T(0, 440)[1] + 1
    serif_print(im, (T(132, 0)[0], name_y), "GREASYCRATEZ", 15, track=2.0, anchor="lm", stretch=1.10, seed=31)
    serif_print(im, (T(694, 0)[0], name_y), "GOLDZ", 15, track=2.4, anchor="lm", stretch=1.10, seed=32)
    engraved_horse(im, 124, 102, 0.46)
    chrome_footswitch(im, FS_C[0], FS_C[1])


# ------------------------------------------------------------------------------------------------------------------
# The deck (ours), THE HUMP and THE SPLIT
# ------------------------------------------------------------------------------------------------------------------
DECK_COLS = (("DRIVE", ("Gain", "Treble", "Output", "Blend")),
             ("VOICE", ("Tone", "Clip", "Bass", "Voice")),
             ("OUTPUT", ("Tight", "Mix", "Level", "Headroom")))
DECK_NAMES = {"Gain": "GAIN", "Treble": "TREBLE", "Output": "OUTPUT", "Blend": "CLEAN BLEND", "Tone": "TONE", "Clip": "CLIP",
              "Bass": "BASS", "Tight": "TIGHT", "Mix": "MIX", "Level": "LEVEL"}


def lay_shadow(im, a, x, y):
    """A thing lying on the desk: a tight contact shadow and a wider soft one, thrown right and down (key light up left)."""
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))


def framed_panel(im, box, seed):
    """A dark panel in a gold frame (the pedal's own paint): the deck and THE HUMP use it."""
    x0, y0, w, h = box
    a = Image.new("L", (w, h), 0)
    ImageDraw.Draw(a).rounded_rectangle([0, 0, w - 1, h - 1], radius=18, fill=255)
    lay_shadow(im, a, x0, y0)
    frame = gold_texture(w, h, seed)
    fm = Image.new("L", frame.size, 0)
    ImageDraw.Draw(fm).rounded_rectangle([0, 0, w - 1, h - 1], radius=18, fill=255)
    im.paste(frame, (x0, y0), fm)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=18, outline=(96, 52, 18, 255), width=2)
    inner = Image.new("RGBA", (w - 16, h - 16), rgba(DECK))
    arr = np.asarray(inner, np.float32).copy()
    arr[:, :, :3] += noise(inner.width, inner.height, seed + 4, blur=0.8, amp=1.5)[:, :, None]
    inner = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    m = Image.new("L", inner.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, inner.width - 1, inner.height - 1], radius=12, fill=255)
    im.paste(inner, (x0 + 8, y0 + 8), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0 + 8, y0 + 8, x0 + w - 9, y0 + h - 9], radius=12, outline=(0, 0, 0, 255), width=1)


def draw_deck(im):
    framed_panel(im, (DX0, PAGE_T, DX1 - DX0, PAGE_B - PAGE_T), 11)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (DX0 + 26, PAGE_T + 22), "GOLD DECK", font(FONT_SEMI, 17), rgba(PRINT_W), track=3.0, anchor="lm")
    tracked(d, (CARD_X0 - 16, PAGE_T + 22), "OURS: NOT ON THE PEDAL", font(FONT_MED, 14), rgba(ACC), track=2.0, anchor="rm")
    d.line([(DX0 + 26, PAGE_T + 34), (CARD_X0 - 16, PAGE_T + 34)], fill=rgba(PRINT_W, 90), width=1)
    for (title, params), cx in zip(DECK_COLS, COL_CX):
        tracked(d, (cx, PAGE_T + 48), title, font(FONT_SEMI, 15), rgba(ACC), track=2.4)
        for r, p in enumerate(params):
            if p in DECK_NAMES:
                tracked(d, (cx, ROW_CY[r] + DKNOB // 2 + NAME_DY), DECK_NAMES[p], font(FONT_SEMI, 17), rgba(PRINT_W), track=1.2)
    # THE SPLIT
    d.line([(CARD_X0 - 6, PAGE_T + 16), (CARD_X0 - 6, PAGE_B - 16)], fill=rgba(PRINT_W, 50), width=1)
    tracked(d, ((CARD_X0 + CARD_X1) / 2, PAGE_T + 22), "THE SPLIT", font(FONT_SEMI, 17), rgba(PRINT_W), track=3.0)
    x, y, w, h = SPLIT_DISP
    d.rounded_rectangle([x - 4, y - 4, x + w + 4, y + h + 4], radius=8, fill=(6, 6, 5, 255), outline=(70, 62, 52, 255), width=1)
    leg = font(FONT_MED, 15)
    for k, (t, col) in enumerate((("CLEAN PATH", CLEAN_COL), ("CLIPPED PATH", DIRTY_COL))):
        lx, ly = CARD_X0 + 14 + k * 140, 284
        d.rounded_rectangle([lx, ly - 7, lx + 14, ly + 7], radius=3, fill=rgba(col))
        d.text((lx + 22, ly - 10), t, font=leg, fill=rgba(PRINT_W, 220))
    d.text((CARD_X0 + 14, 300), "GAIN fades the clean path out", font=leg, fill=rgba(PRINT_W, 170))
    d.text((CARD_X0 + 14, 322), "as the clipped path comes in", font=leg, fill=rgba(PRINT_W, 170))
    d.text((CARD_X0 + 14, 354), "HUMP voice: one stage, the clip in its feedback", font=leg, fill=rgba(PRINT_W, 170))
    d.line([(CARD_X0 + 10, 408), (CARD_X1 - 4, 408)], fill=rgba(PRINT_W, 40), width=1)
    tracked(d, ((CARD_X0 + CARD_X1) / 2, 428), "FOOTSWITCH", font(FONT_SEMI, 15), rgba(ACC), track=2.4)
    tracked(d, ((CARD_X0 + CARD_X1) / 2, 576), "THE PEDAL'S LAMP FOLLOWS THIS KEY", font(FONT_MED, 15), rgba(ACC, 200), track=0.8)
    # THE HUMP
    framed_panel(im, HUMP_BOX, 23)
    d = ImageDraw.Draw(im, "RGBA")
    hx, hy, hw, hh = HUMP_BOX
    tracked(d, (hx + 28, hy + 30), "THE HUMP", font(FONT_SEMI, 17), rgba(PRINT_W), track=3.0, anchor="lm")
    tracked(d, (hx + hw - 24, hy + 30), "OURS: NOT ON THE PEDAL", font(FONT_MED, 14), rgba(ACC), track=1.6, anchor="rm")
    x, y, w, h = HUMP_DISP
    d.rounded_rectangle([x - 4, y - 4, x + w + 4, y + h + 4], radius=8, fill=(6, 6, 5, 255), outline=(70, 62, 52, 255), width=1)
    d.rounded_rectangle([hx + 28, hy + 234 - 2, hx + 42, hy + 234 + 12], radius=3, fill=rgba(DIRTY_COL))
    d.text((hx + 48, hy + 228), "CLIPPED PATH", font=leg, fill=rgba(PRINT_W, 220))
    d.rounded_rectangle([hx + 168, hy + 234 - 2, hx + 182, hy + 234 + 12], radius=3, fill=rgba(CLEAN_COL))
    d.text((hx + 188, hy + 228), "WHAT YOU HEAR", font=leg, fill=rgba(PRINT_W, 220))
    d.text((hx + 28, hy + 251), "turn TREBLE (Gold) or TONE (Hump) to move the curve", font=font(FONT_MED, 14), fill=rgba(PRINT_W, 150))


# --- the response picture: one film strip per voice --------------------------------------------------------------------
FS_AUDIO = 48000.0


def bq_mag(coef, f):
    b0, b1, b2, a1, a2 = coef
    w = 2 * math.pi * f / FS_AUDIO
    z1 = np.exp(-1j * w)
    z2 = z1 * z1
    return np.abs((b0 + b1 * z1 + b2 * z2) / (1 + a1 * z1 + a2 * z2))


def rbj_peak(f0, q, db):
    A = 10 ** (db / 40)
    w = 2 * math.pi * f0 / FS_AUDIO
    al = math.sin(w) / (2 * q)
    c = math.cos(w)
    a0 = 1 + al / A
    return ((1 + al * A) / a0, -2 * c / a0, (1 - al * A) / a0, -2 * c / a0, (1 - al / A) / a0)


def rbj_hshelf(f0, db):
    A = 10 ** (db / 40)
    w = 2 * math.pi * f0 / FS_AUDIO
    c, s = math.cos(w), math.sin(w)
    al = s / 2 * math.sqrt(2)
    sq = 2 * math.sqrt(A) * al
    a0 = (A + 1) - (A - 1) * c + sq
    return (A * ((A + 1) + (A - 1) * c + sq) / a0, -2 * A * ((A - 1) + (A + 1) * c) / a0, A * ((A + 1) + (A - 1) * c - sq) / a0,
            2 * ((A - 1) - (A + 1) * c) / a0, ((A + 1) - (A - 1) * c - sq) / a0)


def treble_db(v):
    return (v - 64) / 64 * 8 if v <= 64 else (v - 64) / 63 * 8


def tone_hz(v):
    return 700 * 8 ** (v / 127)


def clean_amp(g):
    return 1 - 0.9 * g ** 0.8


def dirty_gain(g):
    return 0.4 + 60 * g ** 2.2


def hump_gain(g):
    return 1 + 90 * g * g


FREQ = np.geomspace(40, 16000, 240)


def response(voice, treble_v, tone_v, g=0.5):
    """(clipped path dB, total dB) relative to the clean level, over FREQ: the small-signal view of our model."""
    f = FREQ
    sh = bq_mag(rbj_hshelf(1800, treble_db(treble_v)), f)
    if voice == 0:
        hp = np.abs((1j * f / 120) / (1 + 1j * f / 120))
        pk = bq_mag(rbj_peak(1100, 0.7, 4 + 8 * g), f)
        lp = 1 / np.abs(1 + 1j * f / 6000)
        hd = hp * pk * lp
        cA = clean_amp(g)
        dirty = 1.6 * (1 - cA) / cA * hd / hd.max()
        total = np.abs(1 + dirty * np.exp(-1j * 0.0)) * sh
    else:
        s = 1j * f / 720
        hp = s / (1 + s)
        gts = hump_gain(g)
        lp = 1 / np.abs(1 + 1j * f / tone_hz(tone_v))
        dirty = gts * np.abs(hp) * 0.18
        total = np.abs(1 + gts * hp * 0.18) * lp * sh
    return 20 * np.log10(np.maximum(dirty, 1e-4)), 20 * np.log10(np.maximum(total, 1e-4))


def hump_strip(voice, frames=17):
    x, y, w, h = HUMP_DISP
    S = 2
    strip = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    lo, hi = (-12.0, 18.0) if voice == 0 else (-12.0, 24.0)
    px0, px1, py0, py1 = 40 * S, (w - 14) * S, 44 * S, (h - 30) * S
    for fi in range(frames):
        v = fi / (frames - 1) * 127.0
        im = Image.new("RGBA", (w * S, h * S), (6, 6, 5, 255))
        d = ImageDraw.Draw(im, "RGBA")
        tre, ton = (v, 64.0) if voice == 0 else (64.0, v)
        dirty, total = response(voice, tre, ton)

        def X(fq):
            return px0 + (math.log10(fq) - math.log10(40)) / (math.log10(16000) - math.log10(40)) * (px1 - px0)

        def Y(db_):
            return py1 - (min(max(db_, lo), hi) - lo) / (hi - lo) * (py1 - py0)

        for db_ in range(int(lo), int(hi) + 1, 6):
            d.line([(px0, Y(db_)), (px1, Y(db_))], fill=(60, 54, 46, 255) if db_ else (110, 100, 84, 255), width=S)
            tracked(d, (px0 - 6 * S, Y(db_)), "%+d" % db_ if db_ else "0", font(FONT_MED, 13 * S), rgba(PRINT_W, 150), track=0, anchor="rm")
        for fq, lab in ((100, "100"), (1000, "1k"), (10000, "10k")):
            d.line([(X(fq), py0), (X(fq), py1)], fill=(60, 54, 46, 255), width=S)
            tracked(d, (X(fq), py1 + 12 * S), lab, font(FONT_MED, 13 * S), rgba(PRINT_W, 170), track=0)
        tot = [(X(fq), Y(db_)) for fq, db_ in zip(FREQ, total)]
        drt = [(X(fq), Y(db_)) for fq, db_ in zip(FREQ, dirty)]
        if voice == 0:
            d.polygon(drt + [(px1, py1), (px0, py1)], fill=rgba(DIRTY_COL, 70))
        d.line(drt, fill=rgba(DIRTY_COL), width=2 * S)
        d.line(tot, fill=rgba(CLEAN_COL), width=3 * S)
        # the hump's centre
        k = int(np.argmax(total))
        fc = FREQ[k]
        d.line([(X(fc), Y(total[k]) - 4 * S), (X(fc), py1)], fill=rgba(ACC, 160), width=S)
        tracked(d, (X(fc) + 6 * S, Y(total[k]) - 10 * S), "%.1f kHz" % (fc / 1000.0) if fc >= 1000 else "%d Hz" % int(round(fc, -1)),
                font(FONT_SEMI, 15 * S), rgba(ACC), track=0.5, anchor="lm")
        tracked(d, (px0, 20 * S), "GOLD VOICE" if voice == 0 else "HUMP VOICE", font(FONT_SEMI, 18 * S), rgba(PRINT_W), track=2.0 * S, anchor="lm")
        txt = ("TREBLE %+.1f dB" % treble_db(v)) if voice == 0 else ("TONE %.1f kHz" % (tone_hz(v) / 1000.0))
        tracked(d, (px1, 20 * S), txt, font(FONT_SEMI, 18 * S), rgba(ACC), track=1.5 * S, anchor="rm")
        strip.paste(downsample(im, w, h), (0, fi * h))
    return strip


def split_strip(frames=22):
    x, y, w, h = SPLIT_DISP
    S = 2
    strip = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    for fi in range(frames):
        g = fi / (frames - 1)
        im = Image.new("RGBA", (w * S, h * S), (6, 6, 5, 255))
        d = ImageDraw.Draw(im, "RGBA")
        cA = clean_amp(g)
        gd = dirty_gain(g)
        drive = min(1.0, max(0.0, 20 * math.log10(gd / 0.4) / 43.6))
        base_y, top_y = (h - 40) * S, 40 * S
        for k, (val, col, name, txt) in enumerate(((cA, CLEAN_COL, "CLEAN", "%.1f dB" % (20 * math.log10(cA))),
                                                   (drive, DIRTY_COL, "CLIPPED", "%+.0f dB" % (20 * math.log10(gd))))):
            bx = (36 + k * 124) * S
            bw = 82 * S
            d.rounded_rectangle([bx, top_y, bx + bw, base_y], radius=6 * S, fill=(22, 20, 17, 255), outline=(60, 54, 46, 255), width=S)
            hh = max(3 * S, (base_y - top_y) * val)
            d.rounded_rectangle([bx + 3 * S, base_y - hh, bx + bw - 3 * S, base_y - 2 * S], radius=4 * S, fill=rgba(col))
            tracked(d, (bx + bw / 2, base_y + 14 * S), name, font(FONT_SEMI, 15 * S), rgba(PRINT_W), track=1.5 * S)
            tracked(d, (bx + bw / 2, top_y - 14 * S), txt, font(FONT_SEMI, 17 * S), rgba(col), track=0.5 * S)
        tracked(d, (w * S / 2, h * S - 8 * S), "GAIN %d %%" % round(g * 100), font(FONT_MED, 14 * S), rgba(PRINT_W, 150), track=1.5 * S)
        strip.paste(downsample(im, w, h), (0, fi * h))
    return strip


# ------------------------------------------------------------------------------------------------------------------
# Buttons on the deck
# ------------------------------------------------------------------------------------------------------------------
PILL_H = 52


def deck_pill(text, on, w, h, caption):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    y0, y1 = (DKNOB - PILL_H) / 2 * SS, (DKNOB + PILL_H) / 2 * SS
    r = PILL_H * SS / 2 - SS
    if on:
        glow = Image.new("RGBA", big.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle([SS * 2, y0, w * SS - SS * 2, y1], radius=r, fill=rgba(ACC, 140))
        big = Image.alpha_composite(big, glow.filter(ImageFilter.GaussianBlur(SS * 3)))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS * 2, y0, w * SS - SS * 2, y1], radius=r,
                        fill=rgba(ACC) if on else (30, 27, 23, 255), outline=rgba(ACC) if on else (110, 96, 76, 255), width=int(SS * 1.6))
    tracked(d, (w * SS / 2, (y0 + y1) / 2), text, font(FONT_SEMI, int(PILL_H * SS * 0.40)), (30, 16, 4, 255) if on else rgba(PRINT_W),
            track=SS * 1.4)
    tracked(d, (w * SS / 2, (DKNOB + NAME_DY + 4) * SS), caption, font(FONT_MED, 15 * SS), rgba(ACC if on else PRINT_W, 230), track=SS * 1.0)
    return downsample(big, w, h)


def engage_key(on):
    """The big key: a rubber pad like the pedal's own, lit gold when the effect is on."""
    tx, ty, tw, th = KEY_BOX
    pad = rubber_pad(tw, th, seed=9, radius=12)
    d = ImageDraw.Draw(pad)
    if on:
        d.rounded_rectangle([3, 3, tw - 4, th - 4], radius=10, outline=rgba(ACC, 230), width=3)
        for k in range(3):
            d.rounded_rectangle([3 + k, 3 + k, tw - 4 - k, th - 4 - k], radius=10 - k, outline=rgba(ACC, 40 - 12 * k), width=1)
    emboss_text(pad, (tw / 2, th / 2 - 8), "ON" if on else "OFF", mont(42, 900), track=4.0)
    d = ImageDraw.Draw(pad)
    col = rgba(ACC) if on else (150, 142, 130, 255)
    tracked(d, (tw / 2, th / 2 - 8), "ON" if on else "OFF", mont(42, 900), col, track=4.0)
    tracked(d, (tw / 2, th - 20), "EFFECT ENGAGED" if on else "BYPASSED: TOUCH TO ENGAGE", font(FONT_MED, 15), col, track=1.0)
    return pad


# ------------------------------------------------------------------------------------------------------------------
# TUI helpers
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def readout_def(w, h):
    children = [entry("value", "Label", label("Value", argb(VAL_COL), 24.0), "0 0 %d %d" % (w, h), "No", "Show", "Always")]
    return component_definition([action("Mouse Down", "Q-Link", "Data", "")], children, "00000000")


def frames_of(p):
    return len(CHOICES[p]) if p in CHOICES else 127


def face_widgets():
    wg = []
    for p in ("Gain", "Treble", "Output"):
        c = Q(KNOB_C[p])
        wg.append(dict(kind="face", param=p, x=int(round(c[0] - FACE_S / 2)), y=int(round(c[1] - KCY * FACE_S / KSTRIP)), size=FACE_S,
                       strip="face_gain.png" if p == "Gain" else "face_knob.png", frames=127))
    ls = 24
    lc, fc = Q(LED_C), Q(FS_C)
    wg.append(dict(kind="led", param="Engage", x=int(round(lc[0] - ls / 2)), y=int(round(lc[1] - ls / 2)), size=ls, strip="led_lamp.png", frames=2))
    wg.append(dict(kind="button", param="Engage", x=int(round(fc[0] - FS_HIT / 2)), y=int(round(fc[1] - 68 * PED_S)), w=FS_HIT, h=FS_HIT, on="fs_btn.png", off="fs_btn.png"))
    return wg


def deck_widgets():
    wg = []
    for c, ((title, params), cx) in enumerate(zip(DECK_COLS, COL_CX)):
        for r, p in enumerate(params):
            cy = ROW_CY[r]
            if p in ("Voice", "Headroom"):
                pw, ph = CELL_W, DKNOB + PILL_DY + VAL_H
                wg.append(dict(kind="pill", param=p, x=cx - pw // 2, y=cy - DKNOB // 2, w=pw, h=ph, img="pill_" + p.lower(),
                               text_on="HUMP" if p == "Voice" else "9 V", text_off="GOLD" if p == "Voice" else "18 V",
                               caption="VOICE" if p == "Voice" else "HEADROOM", col=c))
            else:
                wg.append(dict(kind="knob", param=p, cx=cx, cy=cy, size=DKNOB, frames=frames_of(p),
                               strip="deck_knob_%d.png" % frames_of(p), col=c))
    tx, ty, tw, th = KEY_BOX
    wg.append(dict(kind="button", param="Engage", x=tx, y=ty, w=tw, h=th, on="key_on.png", off="key_off.png"))
    for v in range(2):
        wg.append(dict(kind="display", param="Treble" if v == 0 else "Tone", voice=v, x=HUMP_DISP[0], y=HUMP_DISP[1], w=HUMP_DISP[2],
                       h=HUMP_DISP[3], strip="hump_%d.png" % v, nframes=17))
    wg.append(dict(kind="display", param="Gain", voice=None, x=SPLIT_DISP[0], y=SPLIT_DISP[1], w=SPLIT_DISP[2], h=SPLIT_DISP[3],
                   strip="split.png", nframes=22))
    return wg


def pedal_widgets():
    return face_widgets() + deck_widgets()


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        return wd["cx"] - CELL_W // 2, wd["cy"] - wd["size"] // 2, CELL_W, wd["size"] + PILL_DY + VAL_H
    if k in ("face", "led"):
        return wd["x"], wd["y"], wd["size"], wd["size"]
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_qrect(col, gap=QGAP):
    boxes = [widget_box(wd) for wd in deck_widgets() if wd.get("col") == col]
    every = [widget_box(wd) for wd in deck_widgets() if wd.get("col") is not None]
    l = min(b[0] for b in boxes) - gap
    t = min(b[1] for b in every) - gap
    r = max(b[0] + b[2] for b in boxes) + gap
    btm = max(b[1] + b[3] for b in every) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def pedal_qrects():
    return [column_qrect(c) for c in range(3)]


def build_tui(widgets, defs_extra):
    defs = list(defs_extra.items())
    bgc = "ff101214"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "knob":
            name = "deck_knob_%d" % wd["frames"]
            x, y, w, h = widget_box(wd)
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")), "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
        elif k == "face":
            name = "face_" + wd["strip"].split(".")[0]
            ch.append(entry(p + " face", name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["size"], wd["size"]), "Yes", "Hide", "Always", remap=remap))
        elif k == "pill":
            ch.append(entry(p, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "button":
            ch.append(entry(p + " button", "Button", button_data(wd["on"], wd["off"], 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["x"], wd["y"], s, s), "No", "Hide", "Always", remap=remap))
        elif k == "display":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["nframes"]), ("handleName", "Data"))
            inv = ["IndexedEnabling/%d/%d/%s" % (wd["voice"], 2, H("Voice"))] if wd["voice"] is not None else None
            ch.append(entry("display %s" % wd["strip"].split(".")[0], "Image", strip, "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]),
                            "No", "Hide", "Always", remap=remap, invalidating=inv))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], ch, "ff5e4330", bg_image="bg_pedal.png")),
                ("qlinkBoundsData", pedal_qrects())),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, "ff101214", bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", BOOL_TEXT.get(n, ["Off", "On"]))))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def build_qlinks():
    def qmap(groups):
        m = {}
        for c, params in enumerate(groups):
            for r, p in enumerate(params):
                if p:
                    m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    face = [list(DECK_COLS[0][1]), list(DECK_COLS[1][1]), list(DECK_COLS[2][1]), [None] * 4]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(face))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    prog = qmap([list(DECK_COLS[0][1]), list(DECK_COLS[1][1]), list(DECK_COLS[2][1]), ["Engage", None, None, None]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 64, "Gain": 13, "Treble": 52, "Output": 78, "Engage": 1, "Blend": 64, "Tone": 64, "Clip": 0, "Bass": 64,
        "Voice": 0, "Tight": 0, "Mix": 127, "Headroom": 0}
DEMO_TEXT = {"Level": "+0.0 dB", "Gain": "10 %", "Treble": "-1.5 dB", "Output": "-4 dB", "Blend": "Pedal", "Tone": "50 %", "Clip": "Germanium",
             "Bass": "+0.0 dB", "Tight": "0 %", "Mix": "100 %"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    return v / 127.0


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["cx"], wd["cy"] - s // 2 + s + PILL_DY + VAL_H / 2), DEMO_TEXT.get(p, ""), vf, rgba(VAL_COL), track=0.5)
        elif k == "face":
            fi = int(round(norm_of(p) * (wd["frames"] - 1)))
            im.alpha_composite(frame(assets[wd["strip"]], fi, wd["frames"]), (wd["x"], wd["y"]))
        elif k == "pill":
            on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "button":
            im.alpha_composite(assets[wd["on"] if norm_of(p) >= 0.5 else wd["off"]], (wd["x"], wd["y"]))
        elif k == "led":
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["x"], wd["y"]))
        elif k == "display":
            if wd["voice"] is None or wd["voice"] == DEMO["Voice"]:
                fi = int(round(norm_of(p) * (wd["nframes"] - 1)))
                im.alpha_composite(frame(assets[wd["strip"]], fi, wd["nframes"]), (wd["x"], wd["y"]))
    for q in (qrects or []):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def draw_pedal_tab():
    """Desk, then the pedal with its shadows, then the deck and THE HUMP with theirs (so the pedal's shadow stays in the
    gap and never dims the panels' print)."""
    im = Image.open(os.path.join(HERE, "chassis", "desk.png")).convert("RGBA")
    if im.size != (W, HT):
        raise ValueError("tools/chassis/desk.png must be %dx%d" % (W, HT))
    ped = blank(W, HT)
    draw_pedal(ped)
    ped = ped.resize((int(round(W * PED_S)), int(round(HT * PED_S))), Image.LANCZOS)
    lay_shadow(im, ped.getchannel("A"), PED_X, PED_Y)
    im.alpha_composite(ped, (PED_X, PED_Y))
    draw_deck(im)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    for name, dual in (("face_gain.png", True), ("face_knob.png", False)):
        save(name, face_knob_strip(127, -150, 300, dual).resize((FACE_S, FACE_S * 127), Image.LANCZOS))
    save("led_lamp.png", led_strip(24, [None, LED_RED]))
    save("fs_btn.png", blank(FS_HIT, FS_HIT))
    r = DKNOB // 2 - 6
    for fr in sorted({wd["frames"] for wd in deck_widgets() if wd["kind"] == "knob"}):
        if fr == 127:
            save("deck_knob_127.png", deck_knob_strip(r, 127, -150, 300))
        else:
            sweep = 300 if fr > 3 else 120
            save("deck_knob_%d.png" % fr, deck_knob_strip(r, fr, -sweep / 2, sweep))
    for wd in deck_widgets():
        if wd["kind"] == "pill":
            save(wd["img"] + "_on.png", deck_pill(wd["text_on"], True, wd["w"], wd["h"], wd["caption"]))
            save(wd["img"] + "_off.png", deck_pill(wd["text_off"], False, wd["w"], wd["h"], wd["caption"]))
    save("key_on.png", engage_key(True))
    save("key_off.png", engage_key(False))
    save("hump_0.png", hump_strip(0))
    save("hump_1.png", hump_strip(1))
    save("split.png", split_strip())

    bg_pedal = draw_pedal_tab()
    dd = ImageDraw.Draw(bg_pedal, "RGBA")
    for wd in deck_widgets():
        if wd["kind"] == "knob":
            x0 = wd["cx"] - 59
            y0 = wd["cy"] - wd["size"] // 2 + wd["size"] + PILL_DY
            dd.rounded_rectangle([x0, y0, x0 + 118, y0 + VAL_H], radius=5, fill=(4, 4, 3, 255), outline=(70, 62, 52, 255))
    bg_pedal.convert("RGB").save(os.path.join(a.out, "bg_pedal.png"), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    defs = {}
    for fr in sorted({wd["frames"] for wd in deck_widgets() if wd["kind"] == "knob"}):
        defs["deck_knob_%d" % fr] = knob_cell_def("deck_knob_%d.png" % fr, DKNOB, fr)
    for wd in face_widgets():
        if wd["kind"] == "face":
            nm = "face_" + wd["strip"].split(".")[0]
            if nm not in defs:
                defs[nm] = face_knob_def(wd["strip"], wd["size"], wd["frames"])
    tui = build_tui(pedal_widgets(), defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        render_preview(bg_pedal, pedal_widgets(), assets, pedal_qrects()).convert("RGB").save(os.path.join(a.preview, "Goldz - PEDAL.png"))
        render_preview(bg_pedal, pedal_widgets(), assets, None).convert("RGB").save(os.path.join(a.preview, "Goldz - PEDAL (clean).png"))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Goldz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
