# Goldz

![Goldz](docs/screenshots/goldz.png)

A transparent overdrive for Akai MPC standalones, modelled on the famous gold overdrive pedal (a GreasyCratez
recreation: our own code and our own face, no brand, logo or text of the original anywhere in the plugin). A dual-gang
GAIN fades a clean path out as the clipped path comes in, so low settings are a clean boost with a little edge; an
active TREBLE; OUTPUT with plenty of boost in hand; germanium-diode clipping, 2x oversampled, and an 18 V headroom. Ours:
a second **Hump** voice (the classic mid-hump screamer), Germanium / Silicon / LED clipping, Bass, Tight, Mix, a 9 V
starved headroom, a clean blend trim and a BENT page of circuit bends.

- uid `Gldz`, version 0.1.4, effect (stereo in / stereo out), BENT rev GC-71 (verdigris board, a rocking horse with a
  crate on its back in the copper).
- Needs MPC OS 3.10.1 or later with External Plugin Support on (Preferences > Enhancements (Beta)). On the MPC Sample it
  runs as Knob FX (see below). Effects only: there is no MIDI in or out.

## Controls

The pedal's own (on the face, all touchable):

- **GAIN** clean to clipped: the clean share falls from 0 dB to -20 dB as the drive comes up.
- **TREBLE** an active shelf at 1.8 kHz, -8 to +8 dB.
- **OUTPUT** volume, -26 to +12 dB.
- **The chrome footswitch** (touch it) engages the effect; the red lamp is lit when on (true bypass, bit-exact dry).

The deck (ours, not on the pedal): **CLEAN BLEND** (the clean path's level; the middle is the pedal), **TONE** (Hump
voice only), **CLIP** (Germanium, Silicon, LED), **BASS** (a low shelf after the clip), **VOICE** (Gold or Hump),
**TIGHT** (a high-pass before the clip), **MIX** (dry / wet; right is the pedal), **LEVEL** (parameter 0, +-12 dB, unity
at noon), **HEADROOM** (18 V or 9 V starved). Pictures: **THE HUMP** (the drive path's frequency response) and **THE
SPLIT** (how much of GAIN is clean and how much is clipped). The big key under THE SPLIT is a second footswitch.

## Pages and Q-Links (MPC Key 61)

Function keys: **PEDAL**, **BENT**. Q-Links are vertical columns of four, read top to bottom:

| Column | Q-Links | Controls |
|---|---|---|
| A DRIVE | 13, 9, 5, 1 | Gain, Treble, Output, Clean Blend |
| B VOICE | 14, 10, 6, 2 | Tone, Clip, Bass, Voice |
| C OUTPUT | 15, 11, 7, 3 | Tight, Mix, Level, Headroom |

The face is a picture of the real pedal (three knobs in one row), so the Q-Link columns live on the deck. Program Mode
Q-Links: the same three columns, plus Engage on 16. BENT: 13 / 9 / 5 / 1 = Sag, Fizz, Rect, Leak; 14 / 10 / 6 / 2 =
Mud, Hiss, Diode, BEND.

## BENT (REV GC-71)

All inert while BEND is down (bit-identical to the stock pedal, tested). Sag: a tired battery, the rail droops under a
hard hit. Fizz: the op-amp rings on its rail. Rect: a rectifier on the output, the octave up. Leak: a leaky coupling
cap, the sound chokes in the gaps. Mud: a fat cap lets the lows ride in. Hiss: a noisy transistor. Diode: Stock / Flip
(one diode turned round) / Open (diodes out).

## Programs (18)

Init, Clean Boost Glow, Edge Of Breakup, Crunch Rhythm, Warm Lead, Parallel Gold, Bass Warmer, Hump Pusher, Mid Hump
Lead, Tight Stack, Dark Hump, Silicon Bite, LED Fire, Starved Nine Volt, and four "Bent:" programs (Sagging Battery,
Rail Buzz, Rectified Octave, Leaky Coupling).

## MPC Sample (Knob FX)

shortName `GOLDZ`. On the MPC Sample there is no screen: these six are the whole pedal; everything else stays at
program 0's value (engaged, Gold voice, Germanium, Blend at the pedal, Tone / Bass flat, Tight off, Mix full, 18 V).

| Knob | Normal | SHIFT |
|---|---|---|
| 1 | Gain | Voice (Gold / Hump, flips at half turn) |
| 2 | Treble | Clip (Germanium / Silicon / LED) |
| 3 | Output | Bass |

Program 0 (Init) is engaged and audible with no touch: Gain 50 %, Treble flat, Output -7 dB, Level-matched to bypass.
TONE is not on a knob, so on the MPC Sample the Hump voice runs at its default tone (50 %).

## How it works, and what is measured

See `docs/DESIGN.md`. Measured offline by `tests/dsp_test.cpp` (all pass): bypass bit-exact; Bend Off bit-identical;
the clean share falls 0 / -3.1 / -6.4 / -11.0 / -20.0 dB across GAIN; THD at 440 Hz (-10 dBFS) 6.5 / 32.6 / 38.3 % at GAIN
16 / 64 / 112; the Hump voice peaks near 1.4 kHz (GAIN 79 %) with the bass cut; oversampling keeps the folded
harmonics 28 dB down; every program finite and under full scale; 30 s of random settings and block sizes stay bounded.

Levels (house level check, plucked saw and pad against bypass): Init +0.3 / -0.5 dB, peak 0.25; all 18 programs between
-3.8 and +3.1 dB, peaks at most 0.62.

## CPU and memory

About 0.7 % of a block on average on this PC in the host simulator (109 x real time with every bend on in the DSP test);
the MPC is slower and has not been measured. Memory: a few hundred bytes of filter state per instance. Nothing is
allocated, locked, logged or read from disk in `process()`; no threads. 2x oversampling adds 7 samples of latency to the
effect path (the dry path of MIX is delayed to match; bypass is not delayed).

## Not implemented / our reading

- The 18 V rail, the germanium diodes' knee, the 1.1 kHz hump, the treble shelf and the Hump voice's tone range are
  our reading of published circuit descriptions, not measured from a pedal.
- The face is the real pedal's face; the two names at its foot are swapped against the pedal's own places (see DESIGN.md).
- There is no buffered-bypass option and no input buffer colour: the input buffer is transparent.

## Look

The face follows the product photo of the pedal: a sandy, mottled mustard-gold casting (a drafted top plate with a lit
left slope, a shaded right slope and a bright back edge, over a shaded front whose panel has one lit chamfer), three
oxblood cylinder knobs with glossy grey-brown tops, fluted sides and a pointer fin on the skirt (the GAIN knob on its
second, wider step), a small red lamp, GAIN / TREBLE / OUTPUT in a spaced serif and a tall chrome footswitch on a
knurled washer. Ours: the two names read GREASYCRATEZ and GOLDZ, and a fine engraved rocking horse with a record crate
strapped to its back stands where the real pedal's engraving stands. The gold is muted a little towards satin mustard.
The deck and the pictures on the right and below are ours and labelled so.

## Status

Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-20; the Key 61 ran this same build under the version number 0.1.2, before the bump to 0.1.3 (0.1.3 changes only the BENT page's logo). 0.1.1 was a skin-only pass (2026-12-10): built and tested offline; tested on the MPC Key 61 (MPC OS 3.10.1.12) on 2026-12-10. (`python tools/build_all.py`: DSP tests, validator 0 errors / 0 warnings, native + arm32 +
arm64, host_sim PASS. The desktop build and snapshots were made for 0.1.0 and have not been re-run for 0.1.1.)

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez) and [mpcplug.com](https://mpcplug.com).
The plugins are free. [Leave a tip](https://ko-fi.com/greazy).

## Licence

MIT licence. Copyright (c) 2026 GreasyCratez. No third-party DSP code; Barlow Semi Condensed, Montserrat and Sedgwick
Ave (OFL) and DejaVu Serif (Bitstream Vera licence, tools/fonts/LICENSE_DEJAVU) are used for the skin art.

## Changes

* **0.1.4** (2027-01-01): skin only: the pedal and its panels lie on a butcher-block desk. Sound, parameters, Q-Links unchanged.
* **0.1.3** (2026-12-20): BENT page: the Greasy.wtf mark replaces the old crate logo. Sound, parameters, Q-Links unchanged.
* **0.1.2** (2026-12-12): Picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.1** (2026-12-10): Skin only. The pedal redrawn from the photo (casting, knobs, footswitch, print, engraving);
  the page set on one top and bottom line with even gutters; on BENT the "bent" tag and the blue wire no longer cover
  the D1 / D2 labels. No parameter, Q-Link or sound change.
* **0.1.0** (2026-12-10): First build: pedal face, Gold and Hump voices, three diode types, 18 programs, BENT page.
