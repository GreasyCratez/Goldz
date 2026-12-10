# Goldz: design notes

## What it recreates

The gold "transparent" overdrive pedal that became a boutique legend (modelled on the Klon Centaur; our own code and our
own face, no brand name, logo or text of the original in the plugin). Face: GAIN, TREBLE, OUTPUT, one footswitch, one
red lamp. Sources: the maker-independent, widely published circuit analyses (numbers and topology only, no text
copied) and the product photo in `briefs/Goldz-ref/photo_front.jpg` (Wikimedia Commons, CC BY-SA 2.0, reference only,
never shipped). Anything the sources do not give is written below as "our reading".

The topology we model: an input buffer; GAIN is a dual-gang pot, so the clean path fades out as the clipped path comes
in (summed, so low GAIN is a clean boost with a little edge); the clipped path is a gain stage whose feedback gives a
mid hump and a bass cut, into germanium diodes (symmetric, soft knee); a sum; an active TREBLE shelf; OUTPUT with a lot
of clean boost in hand; an 18 V rail inside the 9 V pedal, which is why the clean path stays clean when pushed.

## Engine (src/goldz_engine.h)

- Clean path: the input times `cleanAmp(g) = 1 - 0.9 g^0.8` (0 dB at GAIN 0, -20 dB at GAIN 127; our curve).
- Clipped path (Gold voice): pre-clip high-pass (TIGHT, ours, off at 0), a 120 Hz bass cut, a peak at 1.1 kHz (Q 0.7,
  +4 dB growing to +12 dB with GAIN: the hump, our reading), gain `0.4 + 60 g^2.2`, the diode clip at 2x oversampling,
  a 6 kHz low-pass. Clip curves are `u / (1 + |u|^k)^(1/k)`: k = 2 for germanium (threshold 0.30, a soft knee), k = 4 for
  silicon (0.55) and LED (1.10). Our reading of the diodes; the real part is a pair of germanium diodes.
- Hump voice (ours, the classic mid-hump screamer): the input plus a clipped, gained copy of its part above 720 Hz, so the
  bass stays clean and the mids carry the drive (the clip sits in the feedback of the gain stage), then the TONE low-pass
  (700 Hz to 5.6 kHz, our reading).
- Rail: both paths are summed and pass a soft ceiling, 4.0 (18 V) or 0.55 (9 V starved, ours).
- TREBLE: high shelf at 1.8 kHz, +-8 dB (our reading). BASS (ours): low shelf at 150 Hz, +-9 dB. OUTPUT: -26 .. +12 dB.
  MIX: dry / wet (the dry path is delayed by the oversampler's 7 samples so it stays in phase). LEVEL: +-12 dB.
- Oversampling: a 15-tap Hann-windowed half-band, zero-stuffed up and polyphase down; the only per-sample non-linear
  work is two square roots per oversampled sample. All sin / cos / pow / exp live in the 16-sample control block.
- Bypass is bit-exact (a 4 ms crossfade into and out of it); Bend Off is bit-identical (the bends only run when BEND is
  up, with their own xorshift generator).

### Measured (tests/dsp_test.cpp, host_sim, level_check)

- Clean share against GAIN (0 / 32 / 64 / 96 / 127): 0.0 / -3.1 / -6.4 / -11.0 / -20.0 dB.
- THD at 440 Hz, -10 dBFS in, Init settings: GAIN 16 6.5 %, GAIN 64 32.6 %, GAIN 112 38.3 %.
- Hump voice (GAIN 79 %, TONE 71 %): peak 1413 Hz, +15 dB over 100 Hz, 7 dB over 9 kHz. The small-signal model drawn on
  the HUMP picture puts the Gold voice at 1.1 kHz, Q about 0.55 (+7 dB), the Hump voice at Init at 1.2 kHz, Q about 0.45.
- 2x oversampling: a loud 5 kHz sine at full drive has its folded harmonic 28.6 dB under the fundamental.
- Level: Init +0.3 dB (pluck) / -0.5 dB (pad) against bypass; the 18 programs span -3.8 .. +3.1 dB, peaks at most 0.62.
- CPU: 0.68 % of a block on average in host_sim on this PC (109 x real time with every bend on in the DSP test).

## The face (tools/make_skin.py)

Reference: `briefs/Goldz-ref/photo_front.jpg` (960 x 694; the pedal drawn at 0.447 of the photo, so the body is 411 x 279).
One scale maps photo points to the screen (`T()` in make_skin.py), so positions follow the photo.

| Real pedal | Ours |
|---|---|
| Sandy, brushed mustard-gold paint with strongly drafted sides, worn | The same colour (sampled: 219,150,81 flat, 242,176,102 lit left slope, 135,79,52 shaded right slope), fine grain plus soft mottling, left slope lit and right slope shaded, rounded die-cast corners |
| A bright lip under the top face, then a recessed dark lower panel with orange flanks | The same: lip band, dark panel inset between two orange flanks |
| Three dark maroon cylinder knobs, glossy grey-brown tops, a stepped skirt, a pointer wedge on the skirt (GAIN has a wider, dual-gang step) | The same cylinders drawn from above and in front with one top-left light, flutes, a stepped skirt (a second, wider step on GAIN), a rotating pointer wedge and a faint dash on the top; 127 frames each |
| Small red lamp at the upper left | A small red dome, dark when off, lit with a halo when on (led_glow.py), bound to Engage |
| GAIN / TREBLE / OUTPUT in a spaced serif under the knobs | The same, in DejaVu Serif (Bitstream Vera licence), 13 px, tracked |
| KLON (lower left), CENTAUR (lower right), chrome footswitch right of centre | Our two names. See "what still differs" for their places. Chrome footswitch: knurled washer, short chrome cylinder, at the photo's place |
| An engraved picture on the picture edition | A small engraved rocking horse with a record crate on its back, in the same thin dark line |

The wordmark spin: the maker's name and the engraved picture become **GREASYCRATEZ**, **GOLDZ** and the horse. The horse
is also the BENT page's mascot, hidden in the copper pour.

What still differs: (1) the two names are swapped. The brief put GOLDZ at the lower left and GREASYCRATEZ at the lower
right, but GREASYCRATEZ (12 letters) cannot fit between the footswitch and the right edge at a legible size (the real
"CENTAUR" has 7), so the long name sits where KLON sits and GOLDZ right of the footswitch. (2) The print is a little
larger than the real print (15 px is the least that reads on the MPC). (3) The real finish is sandy and mottled at a
scale a 1x screen cannot show; ours is a calmer grain. (4) The photo's perspective shows the pedal from slightly above;
ours copies that view. (5) The real footswitch cap is a longer, slightly domed cylinder; ours is shorter so it stays
inside its own touch area.

## Reskin 2026-12-10 (0.1.1, skin only)

The second pass on the face, from the handoff `briefs/wave-2026-12-10b-skin-handoff.md`. No parameter, Q-Link, uid or
DSP change: `skins/Q-Links.json` is byte-identical to 0.1.0's. This section replaces the table in "The face" above
where the two differ.

A note on the photo's colours: its front (everything under the top plate) reads 34,13,2, nearly black. That is the
exposure. With the shadows lifted the front is the same gold in shade, one piece with the top. Ours paints it as shaded
gold so the box reads as one casting, as it does to the eye.

| Part | Real pedal (photo) | Ours now |
|---|---|---|
| Top plate | Sandy, mottled gold, 229,159,94 at the left falling to 203,126,35 at the right; wider at the front (the photo's perspective); round back corners, tighter front corners | The same shape through one photo-to-screen scale (0.45). The gold muted a little towards satin mustard (232,172,92 to 204,140,56): fine sand, mottling at three sizes, a few grit specks, a faint satin sheen and a few broad, faint smudges. No brushing lines |
| Drafted sides | A narrow, slightly paler strip on the left with a seam where it bends; a narrow, dark strip on the right (145,84,33) | A 10 px paler left strip with its seam and a soft lit ridge; a 13 px shaded right strip with its seam |
| Back and front edges | A bright highlight along the back edge, strongest at the left; the front edge rolls over | The same highlight, fading to the right; a soft lit band, then the turn-under, at the front |
| Front | A groove in the top's shadow, then the front panel between two flanks, its top chamfer lit (160,99,32) | Groove, lit chamfer with a bright edge, panel a little darker than the flanks, a lit left edge and a shaded right edge on the panel. Shaded gold, not black |
| Knobs | Oxblood cylinders; a glossy, slightly domed top that mirrors a grey room (about 136,130,119); fine flutes; a flange at the foot with small glints; a pointer fin on the flange | Drawn at 4x from above and in front, one top-left light: mirror top with a soft window and a maroon shoulder, a dark fluted side with one highlight band, a flange with the glint, a pointer fin that stands on the flange and hides behind the knob when it points away, plus a fine cream dash on the top so the setting always reads. 127 frames, 88 px |
| GAIN knob | Looks larger at the foot (the dual-gang pot) | A second, wider step under the first |
| Lamp | A small dark red dome left of GAIN | The same; dark when off, lit with a halo when on (led_glow.py). It sits 4 px further left than the photo's so its glow stays off the G |
| Print | Small, spaced, wide serif capitals in one dark brown ink | DejaVu Serif, 15 px, tracked and stretched 10 % wider, one ink (52,30,16) for all five words and the engraving, with the faint unevenness of screen print |
| Footswitch | A knurled washer, a threaded collar, a tall chrome button with a flat, slightly domed top | The same three parts; the button 24 px tall with dark and bright chrome bands and the gold face mirrored low on it; a long soft shadow to the lower right |
| Engraving | The picture edition carries a thin-line engraved figure | A rocking horse with a record crate strapped to its back, in fine single lines with a little engraver's hatching, cut into the paint (dark line, lit lower edge). About 100 x 80 px |
| Shadows | Soft, to the lower right of each knob and the footswitch | The same, baked into the face and clipped to the top plate; each film strip only carries the tight contact shadow, so nothing is cut off at a strip's edge |

The page: 12 px side margins; the pedal, THE HUMP and the deck share one top line and one bottom line (y 8 and 620); the
three Q-Link frames are 152 px wide with 14 px between them, to the deck's edge and to the card's divider (they were 4 px
apart). Frame colour and accent follow the pedal's new gold. Column order and every Q-Link assignment are unchanged.
The landscape layout was kept after weighing the alternatives: a larger pedal (about 490 px wide) would leave the deck
too narrow for three frames and the card.

BENT: the "bent" tag moved to the free copper under the horse (it sat on the D2 label); the blue RECT wire bows further
right and D1 / D2 moved in beside their diodes, so both labels read; the second star moved out of the wire's way.

What still differs, and why:
1. The gold is less saturated than the photo's. House rule: mute loud real colours a little.
2. The print is larger and heavier than the real print (15 px is the least that reads on the MPC), and DejaVu Serif is a
   text serif, not the real wide engraver's roman. No closer free serif is on disk.
3. The two names are still swapped against the pedal's places (the long one only fits on the left).
4. The knob tops carry a fine cream dash the real knobs do not have. It keeps the setting readable when the fin is behind
   the knob.
5. The front is painted lighter than the photo's exposure shows it (see the note above).
6. The photo shows almost no paint wear, so ours has none beyond faint smudges and grit specks.
7. The preview's GAIN is set low (10 %) so the pointer fin shows at the front, as in the photo.

Rounds: eight look-and-fix rounds on this pass: four skin-only renders against the photo at 3x, then four full
`build_all.py` runs each followed by `face_compare.py` and the previews; a fifth full build is the final state. Not reviewed by a second agent yet; the desktop snapshot was not re-run.

## Why the Q-Links are on the deck

The pedal has three knobs, one footswitch and one lamp: nothing to make four columns of four from, and the face is a
picture. So the face is touch only and the deck carries three columns of four:

| Column | Controls |
|---|---|
| A DRIVE (Q-Links 13, 9, 5, 1) | Gain, Treble, Output, Clean Blend (ours, 0 = the pedal) |
| B VOICE (14, 10, 6, 2) | Tone (Hump voice), Clip (Germanium / Silicon / LED), Bass, Voice (Gold / Hump, a pill) |
| C OUTPUT (15, 11, 7, 3) | Tight, Mix, Level, Headroom (18 V / 9 V, a pill) |

Column A is what you play most. The switches are drawn the height of a knob cell with a caption, so all three frames are
the same size and sit evenly. Program Mode Q-Links: the same three columns, plus Engage on 16.

Layout deviation from the Slicez shell: the real pedal is landscape (1.47 : 1), so it does not fill the left column the
way an upright pedal does. It sits at the top of the left side (30 .. 441) and the second picture, THE HUMP, sits under
it; the far-right card is THE SPLIT with the big footswitch key.

## The pictures

- THE HUMP (left, under the pedal): the small-signal frequency response of the drive path, one film strip per voice
  (17 frames each), shown by the Voice parameter and moved by TREBLE (Gold) or TONE (Hump). Orange = the clipped path
  alone, cream = what you hear (clean + clipped, with the shelf). It is a drawing of our model, not a measurement.
- THE SPLIT (far right): two bars, the clean path (dB) and the clipped path's gain (dB), 22 frames bound to GAIN.
- The big key under THE SPLIT, and the chrome footswitch on the pedal, both toggle Engage; the lamp follows.

## BENT (REV GC-71, verdigris, a rocking horse with a crate on its back)

SAG a tired battery: the rail droops with the signal's envelope and the bias walks. FIZZ: the op-amp rings on its rail
(a 7.4 kHz oscillation that grows with the signal). RECT: a rectifier on the output, the octave up. LEAK: a leaky
coupling cap: a gate that chokes the sound in the gaps. MUD: a fat cap lets the lows ride in. HISS: a noisy transistor,
noise that follows the signal. DIODE: Stock / Flip (one diode turned round: asymmetric clipping) / Open (diodes out).
All inert while BEND is down (tested bit-identical).

## Reviews

2026-12-10: seven look-and-fix rounds against `briefs/Goldz-ref/compare.png` (lower panel and flanks, knob colour and
gloss, the pointer wedge and its length behind the knob, serif size, footswitch, BENT parts moved so the horse reads).
Not yet reviewed by a second agent.

2026-12-10, 0.1.1: the reskin pass above (eight more rounds).

2026-12-10, 0.1.1, central review send-back (skin only, round nine, full build): five fixes.

1. BENT: the board legend moved up 32 px (to 360, 534), so the Leak trace along the bottom (y 596) now runs under
   the copyright line instead of through it; the REV line and the copyright line are both clear. The trace keeps
   its route (its pad is fixed under the Leak slot).
2. BENT: the leak cap's label is now one silk line, "C9 10u", to the right of the cap, clear of the hot glue and the
   red MUD clip; the old value and designator were printed on top of each other under the cap. The "leaky cap" note
   moved up 13 px to make room.
3. BENT: "tired battery" moved above the battery (beside BT1), off the battery's bottom edge and the Sag trace.
4. BENT: U2 sits at the upper left corner of its outline like U1 and U4, off the Fizz trace. C12 moved above its
   film cap, out of the legend's way.
5. PEDAL: measured over all 127 Gain frames, the lamp's halo never overlapped the fin (closest 2.8 px at frame 9)
   and ended 8 px before the "G". The lamp moved 3 px down (53, 97; bounds 33 77 40 40) for a wider margin (now 5.0 px), which
   is also where the photo has it: slightly below the label line. It did not move left, because its body would
   then sit on the lit chamfer.

The tucked "bent" tag behind the Diode card stays (family detail). Q-Links.json is unchanged.
