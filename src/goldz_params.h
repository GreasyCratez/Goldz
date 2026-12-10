// goldz_params.h - Goldz parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, the Q-Links and the MPC Sample Knob FX mapping
// depend on it). Only ever append.
//
// The real pedal's face, left to right: GAIN (a dual-gang pot: it fades the clean path out as it brings the clipped
// path in), TREBLE, OUTPUT, the footswitch. Everything else is ours and lives on the deck. Knobs are 0..127 like the
// rest of the family.

#pragma once

namespace gld {

enum P
{
    kLevel,                                     // ours: output trim, +-12 dB. Parameter 0 is nudged by the host on load.
    // --- the pedal face --------------------------------------------------------------------------------------------
    kGain,                                      // GAIN: clean -> clipped
    kTreble,                                    // TREBLE: active treble shelf, cut .. boost
    kOutput,                                    // OUTPUT: volume, with plenty of clean boost in hand
    kEngage,                                    // the footswitch
    // --- ours, on the deck -------------------------------------------------------------------------------------------
    kBlend,                                     // clean blend trim: 64 = the pedal, down = less clean, up = more
    kTone,                                      // Hump voice only: the tone low-pass
    kClip,                                      // Germanium / Silicon / LED diodes
    kBass,                                      // low shelf after the clip, 64 = flat
    kVoice,                                     // Gold / Hump (the mid-hump overdrive voicing)
    kTight,                                     // high-pass before the clip
    kMix,                                       // dry / wet, 127 = the pedal
    kHeadroom,                                  // 18 V (off) / 9 V starved (on)
    // --- BENT page: circuit bends, all inert while Bend is down ----------------------------------------------------------
    kBSag, kBFizz, kBRect, kBLeak, kBMud, kBHiss, kBDiode, kBend,
    kNumParams
};

}  // namespace gld
