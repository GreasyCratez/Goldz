// goldz_map.h - parameter defaults, the plain-value -> engine Settings map and the factory programs.
//
// SPDX-License-Identifier: MIT
//
// Shared by the plugin and tests/dsp_test.cpp, so the tests render exactly the programs the user gets.

#pragma once

#include "goldz_engine.h"
#include "goldz_params.h"

#include <cmath>
#include <initializer_list>

namespace gld {

// Plain defaults, in parameter order (knobs 0..127, choices = index, switches 0/1).
constexpr float kDef[kNumParams] = {
    64,                       // Level: 0 dB
    64, 64, 64,               // Gain, Treble, Output (noon, as the pedal is usually set)
    1,                        // Footswitch on
    64, 64, 0, 64, 0, 0, 127, 0,   // Blend (the pedal), Tone, Clip Germanium, Bass flat, Voice Gold, Tight off, Mix wet, Headroom 18 V
    0, 0, 0, 0, 0, 0, 0, 0,   // BENT
};

inline Settings toSettings(const float* v)
{
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    auto b = [&](int k) { return v[k] >= 0.5f; };
    Settings s;
    s.level = v[kLevel]; s.gain = v[kGain]; s.treble = v[kTreble]; s.output = v[kOutput];
    s.engage = b(kEngage);
    s.blend = v[kBlend]; s.tone = v[kTone]; s.clip = std::clamp(i(kClip), 0, 2); s.bass = v[kBass];
    s.hump = b(kVoice); s.tight = v[kTight]; s.mix = v[kMix]; s.starved = b(kHeadroom);
    s.bend = b(kBend);
    s.bSag = v[kBSag]; s.bFizz = v[kBFizz]; s.bRect = v[kBRect]; s.bLeak = v[kBLeak]; s.bMud = v[kBMud]; s.bHiss = v[kBHiss];
    s.bDiode = std::clamp(i(kBDiode), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

// Factory programs, each built around a different part of the pedal. The last four carry bends.
inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Clean Boost Glow", { { kGain, 14 }, { kTreble, 74 }, { kOutput, 74 } } },
        { "Edge Of Breakup", { { kGain, 40 }, { kTreble, 70 }, { kOutput, 66 } } },
        { "Crunch Rhythm", { { kGain, 78 }, { kTreble, 56 }, { kOutput, 60 }, { kTight, 30 } } },
        { "Warm Lead", { { kGain, 100 }, { kTreble, 84 }, { kOutput, 62 }, { kBass, 74 } } },
        { "Parallel Gold", { { kGain, 110 }, { kMix, 80 }, { kTreble, 72 } } },
        { "Bass Warmer", { { kGain, 30 }, { kBass, 104 }, { kTreble, 50 }, { kOutput, 70 } } },
        { "Hump Pusher", { { kVoice, 1 }, { kGain, 60 }, { kTone, 70 }, { kOutput, 70 } } },
        { "Mid Hump Lead", { { kVoice, 1 }, { kGain, 104 }, { kTone, 54 }, { kClip, 1 }, { kOutput, 62 } } },
        { "Tight Stack", { { kVoice, 1 }, { kGain, 90 }, { kTight, 96 }, { kTone, 80 }, { kClip, 1 }, { kOutput, 84 } } },
        { "Dark Hump", { { kVoice, 1 }, { kGain, 70 }, { kTone, 18 }, { kBass, 80 }, { kOutput, 74 } } },
        { "Silicon Bite", { { kClip, 1 }, { kGain, 84 }, { kTreble, 76 }, { kOutput, 56 } } },
        { "LED Fire", { { kClip, 2 }, { kGain, 96 }, { kTreble, 64 }, { kOutput, 54 } } },
        { "Starved Nine Volt", { { kHeadroom, 1 }, { kGain, 112 }, { kTreble, 60 }, { kOutput, 66 } } },
        { "Bent: Sagging Battery", { { kBend, 1 }, { kBSag, 84 }, { kHeadroom, 1 }, { kGain, 90 }, { kOutput, 70 } } },
        { "Bent: Rail Buzz", { { kBend, 1 }, { kBFizz, 80 }, { kBHiss, 40 }, { kGain, 96 }, { kOutput, 60 } } },
        { "Bent: Rectified Octave", { { kBend, 1 }, { kBRect, 90 }, { kBDiode, 1 }, { kGain, 80 }, { kOutput, 58 } } },
        { "Bent: Leaky Coupling", { { kBend, 1 }, { kBLeak, 80 }, { kBMud, 60 }, { kBDiode, 2 }, { kGain, 100 }, { kOutput, 64 } } },
    };
    return p;
}

}  // namespace gld
