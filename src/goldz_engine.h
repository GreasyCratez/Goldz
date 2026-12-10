// goldz_engine.h - Goldz DSP: a transparent overdrive with a clean blend, modelled on the behaviour of the well-known
// gold overdrive pedal as published circuit analyses describe it (numbers only), plus a mid-hump voice.
//
// SPDX-License-Identifier: MIT
//
// Signal flow (per channel, stereo in / out, a 7-sample latency from the 2x oversampling):
//   in -> CLEAN path: the input, scaled by the GAIN knob's clean share (falls as GAIN rises), headroom limiter
//      -> DIRTY path, GOLD voice : pre-clip high-pass (TIGHT) -> bass cut (120 Hz) -> mid-hump peak (~1.1 kHz) ->
//                                  x GAIN's dirty gain -> 2x oversampled diode clip (Germanium / Silicon / LED) -> 6 kHz low-pass
//      -> DIRTY path, HUMP voice : the input plus a clipped, gained copy of its part above 720 Hz (the clip sits in the
//                                  feedback of the gain stage, so the bass stays clean) -> TONE low-pass
//      -> sum (headroom 18 V, or 9 V starved: a lower ceiling) -> TREBLE high shelf (1.8 kHz, +-8 dB) -> BASS low shelf
//         (150 Hz, +-9 dB) -> OUTPUT -> MIX (dry / wet) -> LEVEL
//   out = footswitch crossfade (4 ms) between the dry input and the effect; bit-exact dry once it is off.
// BENT: six bends and a diode switch, all gated by the Bend master and with their own random generator, so the stock
// path is bit-identical while Bend is Off (and with Bend On and every bend at zero).
//
// Realtime: nothing is allocated in process(). Per-sample work is multiplies, adds and square roots; every sin / cos /
// pow / exp lives in the control block (every 16 samples) and only runs when a setting moved.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace gld {

constexpr float kPi = 3.14159265358979f;
constexpr int kBlk = 16;
constexpr int kDelay = 7;                // latency of the 2x oversampling, in samples at the base rate

inline float clamp127(float v) { return v < 0.0f ? 0.0f : (v > 127.0f ? 127.0f : v); }
inline float clampf(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

// --- parameter maps (shared by the plugin's value text, the skin's picture and the tests) -----------------------------
inline float levelDb(float v) { v = clamp127(v); return v <= 64.0f ? (v - 64.0f) / 64.0f * 12.0f : (v - 64.0f) / 63.0f * 12.0f; }
inline float levelGain(float v) { return std::pow(10.0f, levelDb(v) / 20.0f); }
inline float gain01(float v) { return clamp127(v) / 127.0f; }
inline float cleanAmp(float g) { return 1.0f - 0.9f * std::pow(g, 0.8f); }                       // the dual-gang pot, clean half
inline float dirtyGain(float g) { return 0.4f + 60.0f * std::pow(g, 2.2f); }                    // ... and the clipped half
inline float humpGain(float g) { return 1.0f + 90.0f * g * g; }                                  // Hump voice stage gain
inline float trebleDb(float v) { v = clamp127(v); return v <= 64.0f ? (v - 64.0f) / 64.0f * 8.0f : (v - 64.0f) / 63.0f * 8.0f; }
inline float bassDb(float v) { v = clamp127(v); return v <= 64.0f ? (v - 64.0f) / 64.0f * 9.0f : (v - 64.0f) / 63.0f * 9.0f; }
inline float outDb(float v) { return -26.0f + clamp127(v) / 127.0f * 38.0f; }                    // OUTPUT: -26 .. +12 dB
inline float toneHz(float v) { return 700.0f * std::pow(8.0f, clamp127(v) / 127.0f); }          // 700 Hz .. 5.6 kHz
inline float tightHz(float v) { const float t = clamp127(v) / 127.0f; return 12.0f + 600.0f * t * t; }
inline float blendMul(float v)                                                                    // 64 = 1: the pedal
{
    const float b = (clamp127(v) - 64.0f) / 64.0f;
    return b >= 0.0f ? 1.0f + b : 1.0f + 0.9f * b;
}
inline const char* clipName(int i) { static const char* n[3] = { "Germanium", "Silicon", "LED" }; return n[std::clamp(i, 0, 2)]; }

struct Settings
{
    float level = 64, gain = 64, treble = 64, output = 64;
    bool engage = true;
    float blend = 64, tone = 64;
    int clip = 0;
    float bass = 64;
    bool hump = false;
    float tight = 0, mix = 127;
    bool starved = false;
    bool bend = false;
    float bSag = 0, bFizz = 0, bRect = 0, bLeak = 0, bMud = 0, bHiss = 0;
    int bDiode = 0;                      // 0 Stock, 1 Flip (one diode turned round), 2 Open (diodes out)
};

// --- small filters -------------------------------------------------------------------------------------------------------
struct Bq { float b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0; };
struct BqS
{
    float z1 = 0, z2 = 0;
    inline float run(const Bq& c, float x)
    {
        const float y = c.b0 * x + z1;
        z1 = c.b1 * x - c.a1 * y + z2;
        z2 = c.b2 * x - c.a2 * y;
        return y;
    }
};

inline Bq bqPeak(float fs, float f0, float q, float db)
{
    const float A = std::pow(10.0f, db / 40.0f), w = 2.0f * kPi * f0 / fs, al = std::sin(w) / (2.0f * q), c = std::cos(w);
    const float a0 = 1.0f + al / A;
    Bq r; r.b0 = (1.0f + al * A) / a0; r.b1 = -2.0f * c / a0; r.b2 = (1.0f - al * A) / a0; r.a1 = -2.0f * c / a0; r.a2 = (1.0f - al / A) / a0;
    return r;
}
inline Bq bqHighShelf(float fs, float f0, float db)
{
    const float A = std::pow(10.0f, db / 40.0f), w = 2.0f * kPi * f0 / fs, c = std::cos(w), s = std::sin(w);
    const float al = s / 2.0f * std::sqrt(2.0f), sq = 2.0f * std::sqrt(A) * al;
    const float a0 = (A + 1) - (A - 1) * c + sq;
    Bq r;
    r.b0 = A * ((A + 1) + (A - 1) * c + sq) / a0; r.b1 = -2 * A * ((A - 1) + (A + 1) * c) / a0; r.b2 = A * ((A + 1) + (A - 1) * c - sq) / a0;
    r.a1 = 2 * ((A - 1) - (A + 1) * c) / a0; r.a2 = ((A + 1) - (A - 1) * c - sq) / a0;
    return r;
}
inline Bq bqLowShelf(float fs, float f0, float db)
{
    const float A = std::pow(10.0f, db / 40.0f), w = 2.0f * kPi * f0 / fs, c = std::cos(w), s = std::sin(w);
    const float al = s / 2.0f * std::sqrt(2.0f), sq = 2.0f * std::sqrt(A) * al;
    const float a0 = (A + 1) + (A - 1) * c + sq;
    Bq r;
    r.b0 = A * ((A + 1) - (A - 1) * c + sq) / a0; r.b1 = 2 * A * ((A - 1) - (A + 1) * c) / a0; r.b2 = A * ((A + 1) - (A - 1) * c - sq) / a0;
    r.a1 = -2 * ((A - 1) + (A + 1) * c) / a0; r.a2 = ((A + 1) + (A - 1) * c - sq) / a0;
    return r;
}

// the clip curves: u / (1 + |u|^k)^(1/k), k = 2 (germanium: a soft knee) or 4 (silicon, LED: harder)
inline float clip2(float u) { return u / std::sqrt(1.0f + u * u); }
inline float clip4(float u) { const float u2 = u * u; return u / std::sqrt(std::sqrt(1.0f + u2 * u2)); }

class Engine
{
public:
    void prepare(float fs)
    {
        fs_ = fs > 8000.0f ? fs : 48000.0f;
        // the half-band (a Hann-windowed sinc, 15 taps): taps at the odd offsets plus the centre 1/2
        float sum = 0.0f;
        float h[15];
        for (int k = 0; k < 15; ++k)
        {
            const int n = k - 7;
            const float win = 0.5f * (1.0f + std::cos(kPi * (float)n / 8.0f));
            h[k] = n == 0 ? 0.5f : ((n & 1) ? std::sin(kPi * (float)n * 0.5f) / (kPi * (float)n) * win : 0.0f);
            sum += h[k];
        }
        for (int k = 0; k < 15; ++k) h[k] /= sum;
        for (int j = 0; j < 8; ++j) hh_[j] = h[2 * j];
        hc_ = h[7];
        envA_ = 1.0f - std::exp(-1.0f / (0.004f * fs_));
        envR_ = 1.0f - std::exp(-1.0f / (0.120f * fs_));
        hp720_ = 1.0f / (1.0f + 2.0f * kPi * 720.0f / fs_);
        hp120_ = 1.0f / (1.0f + 2.0f * kPi * 120.0f / fs_);
        lp6k_ = 1.0f - std::exp(-2.0f * kPi * 6000.0f / fs_);
        lp200_ = 1.0f - std::exp(-2.0f * kPi * 200.0f / fs_);
        dcA_ = 1.0f - std::exp(-2.0f * kPi * 20.0f / fs_);
        rampN_ = std::max(1, (int)(0.004f * fs_));
        reset();
    }

    void reset()
    {
        for (Chan& c : ch_) c = Chan();
        sm_ = Smooth(); first_ = true; rng_ = 0x9E3779B9u; fizzC_ = 1.0f; fizzS_ = 0.0f;
        engageG_ = tgtEngage_ = s_.engage ? 1.0f : 0.0f;
    }

    void set(const Settings& s) { s_ = s; tgtEngage_ = s.engage ? 1.0f : 0.0f; if (first_) engageG_ = tgtEngage_; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        for (int i = 0; i < n; i += kBlk)
        {
            const int m = std::min(kBlk, n - i);
            control();
            if (engageG_ <= 0.0f && tgtEngage_ <= 0.0f)
            {
                // bypassed and settled: dry, bit for bit (the engine still listens, so the state is warm at engage)
                for (int k = 0; k < m; ++k)
                {
                    outL[i + k] = inL[i + k];
                    outR[i + k] = inR[i + k];
                    sample(ch_[0], inL[i + k]);
                    sample(ch_[1], inR[i + k]);
                }
                continue;
            }
            for (int k = 0; k < m; ++k)
            {
                const float dl = inL[i + k], dr = inR[i + k];
                const float wl = sample(ch_[0], dl), wr = sample(ch_[1], dr);
                if (engageG_ < tgtEngage_) engageG_ = std::min(tgtEngage_, engageG_ + 1.0f / (float)rampN_);
                else if (engageG_ > tgtEngage_) engageG_ = std::max(tgtEngage_, engageG_ - 1.0f / (float)rampN_);
                if (engageG_ >= 1.0f) { outL[i + k] = wl; outR[i + k] = wr; }
                else if (engageG_ <= 0.0f) { outL[i + k] = dl; outR[i + k] = dr; }
                else { outL[i + k] = dl + (wl - dl) * engageG_; outR[i + k] = dr + (wr - dr) * engageG_; }
            }
        }
    }

    // measurement hooks for the tests
    float cleanShare() const { return sm_.cA; }

private:
    struct Chan
    {
        float xh[8] = {};                       // input history (xh[7] is the input delayed by the oversampler's latency)
        float uh[8] = {};                       // clipper input history (base rate)
        float w0h[8] = {};                      // clipper output, even phase
        float w1h[5] = {};                      // clipper output, odd phase
        float tightX = 0, tightY = 0, hpX = 0, hpY = 0;
        BqS peak, tre, bas;
        float lpPost = 0, lpTone = 0, lpMud = 0, dcRect = 0;
        float env = 0, envD = 0, gateG = 1.0f;
    };
    struct Smooth { float cA = 1, dG = 1, hG = 1, out = 1, lvl = 1, mix = 1, tightA = 1, toneA = 0.5f, blend = 1, hr = 4, vt = 0.5f, amp = 0.5f; };

    float rnd()                                  // a private xorshift: the bends' own randomness
    {
        rng_ ^= rng_ << 13; rng_ ^= rng_ >> 17; rng_ ^= rng_ << 5;
        return (float)(rng_ >> 8) * (1.0f / 8388608.0f) - 1.0f;
    }

    // every 16 samples: smooth the targets, recompute filters that moved
    void control()
    {
        const Settings& s = s_;
        const float g = gain01(s.gain);
        const float cA = cleanAmp(g) * blendMul(s.blend);
        const float dG = s.hump ? 0.0f : dirtyGain(g);
        const float hG = s.hump ? humpGain(g) : 1.0f;
        const float outG = std::pow(10.0f, outDb(s.output) / 20.0f) * kOutTrim;
        const float lvl = levelGain(s.level);
        const float mix = clamp127(s.mix) / 127.0f;
        const float blH = 1.0f + 0.7f * std::max(0.0f, blendMul(s.blend) - 1.0f);
        const float tA = 1.0f / (1.0f + 2.0f * kPi * tightHz(s.tight) / fs_);
        const float toneA = 1.0f - std::exp(-2.0f * kPi * toneHz(s.tone) / fs_);
        static const float vts[3] = { 0.30f, 0.55f, 1.10f };       // diode thresholds (our reading): Ge, Si, LED
        static const float amps[3] = { 0.50f, 0.60f, 0.85f };      // what comes out of the clip
        const float vt = vts[std::clamp(s.clip, 0, 2)];
        const float amp = amps[std::clamp(s.clip, 0, 2)];
        const float hr = s.starved ? 0.55f : 4.0f;
        auto sl = [&](float& cur, float tgt) { cur += (tgt - cur) * (first_ ? 1.0f : 0.35f); };
        sl(sm_.cA, cA); sl(sm_.dG, dG); sl(sm_.hG, hG); sl(sm_.out, outG); sl(sm_.lvl, lvl); sl(sm_.mix, mix);
        sl(sm_.blend, blH); sl(sm_.tightA, tA); sl(sm_.toneA, toneA); sl(sm_.hr, hr); sl(sm_.vt, vt); sl(sm_.amp, amp);
        if (first_ || s.gain != lastGain_ || s.treble != lastTreble_ || s.bass != lastBass_ || s.hump != lastHump_)
        {
            const float peakDb = 4.0f + 8.0f * g;
            peakC_ = bqPeak(fs_, 1100.0f, 0.7f, peakDb);
            treC_ = bqHighShelf(fs_, 1800.0f, trebleDb(s.treble));
            basC_ = bqLowShelf(fs_, 150.0f, bassDb(s.bass));
            lastGain_ = s.gain; lastTreble_ = s.treble; lastBass_ = s.bass; lastHump_ = s.hump;
        }
        first_ = false;
    }

    // 2x oversampled clip of one pre-scaled value; returns the clipped value in -1..1 units (k = 2 or 4)
    inline float clipOS(Chan& c, float u, int clipKind, int diode, float bias)
    {
        // upsample (two outputs per input)
        for (int j = 7; j > 0; --j) c.uh[j] = c.uh[j - 1];
        c.uh[0] = u;
        float u0 = 0.0f;
        for (int j = 0; j < 8; ++j) u0 += hh_[j] * c.uh[j];
        u0 *= 2.0f;
        const float u1 = c.uh[3];
        float w0 = clipOne(u0 + bias, clipKind, diode), w1 = clipOne(u1 + bias, clipKind, diode);
        // decimate
        for (int j = 7; j > 0; --j) c.w0h[j] = c.w0h[j - 1];
        c.w0h[0] = w0;
        float z = hc_ * c.w1h[3];
        for (int j = 0; j < 8; ++j) z += hh_[j] * c.w0h[j];
        for (int j = 4; j > 0; --j) c.w1h[j] = c.w1h[j - 1];
        c.w1h[0] = w1;
        return z;
    }

    inline float clipOne(float u, int kind, int diode) const
    {
        if (diode == 2) return clip4(u * 0.45f) * 1.0f;                    // Open: no diodes, the op-amp's own rails
        if (diode == 1)                                                    // Flip: one side has two diodes in series
            return u >= 0.0f ? (kind == 0 ? clip2(u) : clip4(u)) : 1.7f * (kind == 0 ? clip2(u / 1.7f) : clip4(u / 1.7f));
        return kind == 0 ? clip2(u) : clip4(u);
    }

    float sample(Chan& c, float x)
    {
        const Settings& s = s_;
        for (int j = 7; j > 0; --j) c.xh[j] = c.xh[j - 1];
        c.xh[0] = x;
        const float d7 = c.xh[7];
        const float ax = std::fabs(x);
        c.env += ((ax > c.env) ? envA_ : envR_) * (ax - c.env);
        // pre-clip
        float t = x;
        { const float y = sm_.tightA * (c.tightY + t - c.tightX); c.tightX = t; c.tightY = y; t = y; }
        const int kind = s_.clip == 0 ? 0 : 1;
        float dirty, clean;
        float bias = 0.0f;
        float sagK = 1.0f;
        if (s.bend && s.bSag > 0.0f)
        {
            const float a = s.bSag / 127.0f;
            sagK = 1.0f / (1.0f + a * c.env * 6.0f);                       // the rail droops under a hard hit
            bias = a * c.env * 0.35f;                                      // ... and the bias walks with it
        }
        if (!s.hump)
        {
            float v;
            { const float y = hp120_ * (c.hpY + t - c.hpX); c.hpX = t; c.hpY = y; v = y; }
            v = c.peak.run(peakC_, v);
            const float u = v * sm_.dG / sm_.vt * sagK;
            float fz = (s.bend && s.bFizz > 0.0f) ? bendFizz(c, s.bFizz) : 0.0f;
            const float z = clipOS(c, u + fz, kind, s.bend ? s.bDiode : 0, bias);
            c.lpPost += lp6k_ * (z * sm_.amp - c.lpPost);
            dirty = c.lpPost;
            clean = d7 * sm_.cA;
        }
        else
        {
            float hp;
            { const float y = hp720_ * (c.hpY + t - c.hpX); c.hpX = t; c.hpY = y; hp = y; }
            const float u = hp * sm_.hG / sm_.vt * 0.5f * sagK;
            float fz = (s.bend && s.bFizz > 0.0f) ? bendFizz(c, s.bFizz) : 0.0f;
            const float z = clipOS(c, u + fz, kind, s.bend ? s.bDiode : 0, bias);
            dirty = z * sm_.amp * 0.8f;
            clean = d7 * sm_.blend;
        }
        if (s.bend)
        {
            if (s.bRect > 0.0f)                                            // a full-wave rectifier: the octave up
            {
                const float r = std::fabs(dirty);
                c.dcRect += dcA_ * (r - c.dcRect);
                dirty += s.bRect / 127.0f * 0.9f * (r - c.dcRect);
            }
            if (s.bMud > 0.0f)                                             // a fat coupling cap: the lows ride in
            {
                c.lpMud += lp200_ * (dirty - c.lpMud);
                dirty += s.bMud / 127.0f * 1.2f * c.lpMud;
            }
            if (s.bHiss > 0.0f)                                            // a noisy transistor, hissing with the signal
                dirty += s.bHiss / 127.0f * 0.12f * rnd() * std::sqrt(c.env);
            if (s.bLeak > 0.0f)                                            // a leaky cap: the sound chokes in the gaps
            {
                const float th = 0.004f + s.bLeak / 127.0f * 0.12f;
                const float tgt = std::min(1.0f, c.env / th);
                c.gateG += 0.002f * (tgt * tgt - c.gateG);
                dirty *= c.gateG;
                clean *= c.gateG;
            }
        }
        // the 9 V / 18 V rail: a ceiling on what the stage can swing
        float sum = clean + dirty;
        {
            const float q = sum / sm_.hr, q2 = q * q;
            sum = sum / std::sqrt(std::sqrt(1.0f + q2 * q2));
        }
        if (s.hump) c.lpTone += sm_.toneA * (sum - c.lpTone), sum = c.lpTone;
        float y = c.tre.run(treC_, sum);
        y = c.bas.run(basC_, y);
        y *= sm_.out;
        y = d7 + (y - d7) * sm_.mix;
        y *= sm_.lvl;
        if (!std::isfinite(y)) { c = Chan(); y = 0.0f; }
        return y;
    }

    float bendFizz(Chan& c, float amt)
    {
        // a rail oscillation near 7.4 kHz that grows with the signal, the same on both channels (rotating phasor)
        if (&c == &ch_[0])
        {
            const float w = 2.0f * kPi * 7400.0f / fs_;
            const float cs = std::cos(w), sn = std::sin(w);
            const float nc = fizzC_ * cs - fizzS_ * sn;
            fizzS_ = fizzC_ * sn + fizzS_ * cs; fizzC_ = nc;
            const float r = fizzC_ * fizzC_ + fizzS_ * fizzS_;
            fizzC_ /= std::sqrt(r); fizzS_ /= std::sqrt(r);
        }
        return amt / 127.0f * 1.5f * std::min(1.0f, c.env * 6.0f) * fizzS_;
    }

    static constexpr float kOutTrim = 0.72f;       // calibration: the default settings land near the bypass level

    float fs_ = 48000.0f;
    Settings s_;
    Chan ch_[2];
    Smooth sm_;
    Bq peakC_, treC_, basC_;
    float hh_[8] = {}, hc_ = 0.5f;
    float envA_ = 0.01f, envR_ = 0.0002f, hp720_ = 0.9f, hp120_ = 0.98f, lp6k_ = 0.5f, lp200_ = 0.02f, dcA_ = 0.003f;
    float lastGain_ = -1, lastTreble_ = -1, lastBass_ = -1;
    bool lastHump_ = false, first_ = true;
    float engageG_ = 1.0f, tgtEngage_ = 1.0f;
    int rampN_ = 192;
    uint32_t rng_ = 0x9E3779B9u;
    float fizzC_ = 1.0f, fizzS_ = 0.0f;
};

}  // namespace gld
