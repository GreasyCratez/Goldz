// dsp_test.cpp - Goldz engine tests. Built and run by tools/run_tests.py (exit code = number of failures).
//
// SPDX-License-Identifier: MIT

#include "goldz_engine.h"
#include "goldz_map.h"
#include "goldz_params.h"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <random>
#include <vector>

using namespace gld;

static int gFail = 0;
static void check(bool ok, const char* what)
{
    std::printf("%s  %s\n", ok ? "PASS" : "FAIL", what);
    if (!ok) ++gFail;
}

constexpr float FS = 48000.0f;

static std::vector<float> defaults()
{
    std::vector<float> v(kNumParams);
    for (int i = 0; i < kNumParams; ++i) v[(size_t)i] = kDef[i];
    return v;
}

static void sawIn(std::vector<float>& L, std::vector<float>& R, int n, float amp = 0.5f)
{
    L.resize((size_t)n); R.resize((size_t)n);
    for (int i = 0; i < n; ++i)
    {
        const double t = i / (double)FS;
        double s = 0.0;
        for (double f : { 110.0, 138.6, 164.8 }) s += 2.0 * std::fmod(t * f, 1.0) - 1.0;
        L[(size_t)i] = (float)(amp * s / 3.0);
        R[(size_t)i] = (float)(amp * s / 3.0 * 0.9);
    }
}

static void sineIn(std::vector<float>& L, std::vector<float>& R, int n, float f, float amp = 0.5f)
{
    L.resize((size_t)n); R.resize((size_t)n);
    for (int i = 0; i < n; ++i) L[(size_t)i] = R[(size_t)i] = amp * (float)std::sin(2.0 * 3.14159265358979 * f * i / FS);
}

static void render(const std::vector<float>& v, const std::vector<float>& inL, const std::vector<float>& inR,
                   std::vector<float>& oL, std::vector<float>& oR, int block = 128)
{
    auto e = std::make_unique<Engine>();
    e->prepare(FS);
    const int n = (int)inL.size();
    oL.assign((size_t)n, 0.0f); oR.assign((size_t)n, 0.0f);
    const Settings s = toSettings(v.data());
    for (int i = 0; i < n; i += block)
    {
        const int m = std::min(block, n - i);
        e->set(s);
        e->process(inL.data() + i, inR.data() + i, oL.data() + i, oR.data() + i, m);
    }
}

static double rms(const std::vector<float>& x, size_t a, size_t b)
{
    double s = 0.0;
    for (size_t i = a; i < b && i < x.size(); ++i) s += (double)x[i] * x[i];
    return std::sqrt(s / std::max<size_t>(1, b - a));
}
static double peak(const std::vector<float>& x)
{
    double p = 0.0;
    for (float s : x) p = std::max(p, (double)std::fabs(s));
    return p;
}
static bool finite(const std::vector<float>& x)
{
    for (float s : x) if (!std::isfinite(s)) return false;
    return true;
}
static double db(double x) { return 20.0 * std::log10(x + 1e-12); }

// magnitude of a tone's fundamental / total: DFT at f over whole cycles of the last part
static double bin(const std::vector<float>& x, double f, size_t a, size_t b)
{
    double re = 0, im = 0;
    for (size_t i = a; i < b; ++i) { const double w = 2.0 * 3.14159265358979 * f * (double)i / FS; re += x[i] * std::cos(w); im += x[i] * std::sin(w); }
    return 2.0 * std::sqrt(re * re + im * im) / (double)(b - a);
}

static double thd(const std::vector<float>& x, double f)
{
    const size_t a = 24000, b = x.size();
    const double fund = bin(x, f, a, b);
    double h = 0.0;
    for (int k = 2; k <= 9; ++k) { const double m = bin(x, f * k, a, b); h += m * m; }
    return std::sqrt(h) / std::max(1e-9, fund);
}

static void testBypass()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 48000);
    auto v = defaults();
    v[kEngage] = 0;
    render(v, L, R, oL, oR);
    bool same = true;
    for (size_t i = 0; i < L.size(); ++i) same = same && oL[i] == L[i] && oR[i] == R[i];
    check(same, "bypass (Engage off) is bit-exact dry");
}

static void testBendOff()
{
    std::vector<float> L, R;
    sawIn(L, R, 96000);
    std::mt19937 rng(7);
    bool allSame = true, onZeroSame = true;
    for (int voice = 0; voice < 2; ++voice)
        for (int clip = 0; clip < 3; ++clip)
        {
            auto a = defaults();
            a[kVoice] = (float)voice; a[kClip] = (float)clip; a[kGain] = 90; a[kTight] = 40;
            auto b = a;
            for (int k = kBSag; k <= kBHiss; ++k) b[(size_t)k] = (float)(rng() % 128);
            b[kBDiode] = (float)(rng() % 3);
            b[kBend] = 0;
            auto c = a;
            c[kBend] = 1;
            std::vector<float> aL, aR, bL, bR, cL, cR;
            render(a, L, R, aL, aR);
            render(b, L, R, bL, bR);
            render(c, L, R, cL, cR);
            for (size_t i = 0; i < L.size(); ++i)
            {
                allSame = allSame && aL[i] == bL[i] && aR[i] == bR[i];
                onZeroSame = onZeroSame && aL[i] == cL[i] && aR[i] == cR[i];
            }
        }
    check(allSame, "Bend Off: bit-identical whatever the bend knobs say (both voices, 3 diodes)");
    check(onZeroSame, "Bend On with every bend at zero: bit-identical to stock");
}

static void testCleanShare()
{
    // small tone (-40 dBFS): the clean path dominates at low GAIN; measure the transmitted level, gain by gain
    std::vector<float> L, R, oL, oR;
    sineIn(L, R, 48000, 1000.0f, 0.01f);
    double prev = 1e9;
    bool falling = true;
    std::printf("      clean share (dB) by GAIN:");
    for (int g : { 0, 32, 64, 96, 127 })
    {
        const double share = db(cleanAmp((float)g / 127.0f));
        std::printf(" %d:%.1f", g, share);
        falling = falling && share < prev; prev = share;
    }
    std::printf("\n");
    check(falling && db(cleanAmp(1.0f)) < -15.0 && db(cleanAmp(0.0f)) > -0.1, "the clean share falls as GAIN rises (0 dB .. below -15 dB)");
    auto v = defaults();
    v[kGain] = 0;
    render(v, L, R, oL, oR);
    const double a = bin(oL, 1000.0, 24000, 48000) / 0.01;
    std::printf("      GAIN 0: small-signal gain %.2f (%.1f dB)\n", a, db(a));
    check(std::fabs(db(a)) < 14.0 && a > 0.05, "GAIN 0 is a clean boost: the signal passes with plenty of level");
}

static void testThd()
{
    std::vector<float> L, R, oL, oR;
    sineIn(L, R, 48000, 440.0f, 0.3f);
    double last = 0.0;
    bool rising = true;
    std::printf("      THD at 440 Hz, -10 dBFS in:");
    for (int g : { 16, 64, 112 })
    {
        auto v = defaults();
        v[kGain] = (float)g;
        render(v, L, R, oL, oR);
        const double t = thd(oL, 440.0);
        std::printf(" gain %d: %.1f %%", g, t * 100.0);
        rising = rising && t > last * 0.95; last = t;
    }
    std::printf("\n");
    check(rising && last > 0.10, "distortion rises with GAIN (a clean edge at the bottom, driven at the top)");
}

static void testHump()
{
    // Hump voice: the stage's own small-signal response; find the peak of the response of the voice with a quiet tone
    std::vector<float> L, R, oL, oR;
    auto v = defaults();
    v[kVoice] = 1; v[kGain] = 100; v[kTone] = 90; v[kTreble] = 64;
    double best = 0.0, bestF = 0.0, lo = 1e9, hi = 0.0;
    double resp[40];
    int n = 0;
    for (double f = 100.0; f < 9000.0 && n < 40; f *= 1.18, ++n)
    {
        sineIn(L, R, 24000, (float)f, 0.002f);
        render(v, L, R, oL, oR);
        const double m = bin(oL, f, 12000, 24000) / 0.002;
        resp[n] = m;
        if (m > best) { best = m; bestF = f; }
    }
    lo = resp[0]; hi = resp[n - 1];
    std::printf("      Hump voice (GAIN 79 %%, tone 71 %%): peak %.0f Hz, +%.1f dB over 100 Hz, %.1f dB over 9 kHz\n", bestF, db(best / lo), db(best / hi));
    check(bestF > 500.0 && bestF < 3000.0 && db(best / lo) > 6.0, "Hump voice: a mid hump, centred between 500 Hz and 3 kHz, with the bass cut");
    // the clipped signal stays level: an input twice as loud does not come out twice as loud
    sineIn(L, R, 48000, 1000.0f, 0.1f);
    render(v, L, R, oL, oR);
    const double a = bin(oL, 1000.0, 24000, 48000);
    sineIn(L, R, 48000, 1000.0f, 0.2f);
    render(v, L, R, oL, oR);
    const double b = bin(oL, 1000.0, 24000, 48000);
    check(b < 1.5 * a, "Hump voice clips: double the input, well under double the output");
}

static void testLevel()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 4 * 48000);
    const double inRms = rms(L, 0, L.size());
    auto v = defaults();
    render(v, L, R, oL, oR);
    const double d = db(rms(oL, 48000, oL.size()) / rms(L, 48000, L.size()));
    std::printf("      Init: %+.2f dB vs the dry saw chord\n", d);
    (void)inRms;
    check(std::fabs(d) < 2.0, "Init lands within 2 dB of bypass");
}

static void testAlias()
{
    // a loud 5 kHz sine through the hardest setting: the alias products (not harmonics) stay well down
    std::vector<float> L, R, oL, oR;
    sineIn(L, R, 48000, 5000.0f, 0.7f);
    auto v = defaults();
    v[kGain] = 127; v[kClip] = 1;
    render(v, L, R, oL, oR);
    // the 5 kHz sine's odd harmonics: 15 kHz, 25 kHz folds to 23 kHz... compare an alias line (23 kHz) to the fundamental
    const double fund = bin(oL, 5000.0, 24000, 48000);
    const double al = bin(oL, 23000.0, 24000, 48000);
    std::printf("      5 kHz at full drive: alias at 23 kHz %.1f dB below the fundamental\n", db(fund / std::max(al, 1e-9)));
    check(db(fund / std::max(al, 1e-9)) > 24.0, "2x oversampling keeps the folded harmonics down");
}

static void testPrograms()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 4 * 48000);
    const double inRms = rms(L, 0, L.size());
    int n = 0;
    for (const ProgDef& pd : programs())
    {
        auto v = defaults();
        for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
        render(v, L, R, oL, oR);
        const double p = std::max(peak(oL), peak(oR));
        const double r = std::sqrt(0.5 * (rms(oL, 0, oL.size()) * rms(oL, 0, oL.size()) + rms(oR, 0, oR.size()) * rms(oR, 0, oR.size())));
        const double d = db(r / inRms);
        char msg[160];
        std::snprintf(msg, sizeof msg, "program %-24s finite, peak %.2f < 1, rms %+.1f dB vs input (-5 .. +4)", pd.name, p, d);
        check(finite(oL) && finite(oR) && p < 1.0 && d > -5.0 && d < 4.0, msg);
        ++n;
    }
    std::printf("      %d programs\n", n);
}

static void testFuzz()
{
    std::mt19937 rng(1234);
    auto e = std::make_unique<Engine>();
    e->prepare(FS);
    std::vector<float> L, R;
    sawIn(L, R, 30 * 48000, 0.8f);
    std::vector<float> oL(L.size()), oR(R.size());
    auto v = defaults();
    size_t i = 0;
    double pk = 0.0;
    bool fin = true;
    while (i < L.size())
    {
        const int m = std::min<int>(32 + (int)(rng() % 481), (int)(L.size() - i));
        for (int k = 0; k < kNumParams; ++k)
        {
            if (rng() % 6 != 0) continue;
            if (k == kClip || k == kBDiode) v[(size_t)k] = (float)(rng() % 3);
            else if (k == kEngage || k == kVoice || k == kHeadroom || k == kBend) v[(size_t)k] = (float)(rng() % 2);
            else v[(size_t)k] = (float)(rng() % 128);
        }
        e->set(toSettings(v.data()));
        e->process(L.data() + i, R.data() + i, oL.data() + i, oR.data() + i, m);
        for (int k = 0; k < m; ++k)
        {
            fin = fin && std::isfinite(oL[i + k]) && std::isfinite(oR[i + k]);
            pk = std::max(pk, (double)std::max(std::fabs(oL[i + k]), std::fabs(oR[i + k])));
        }
        i += (size_t)m;
    }
    char msg[120];
    std::snprintf(msg, sizeof msg, "fuzz: 30 s of random settings and block sizes: finite, peak %.2f < 16", pk);
    check(fin && pk < 16.0, msg);
}

static void testCpu()
{
    std::vector<float> L, R, oL, oR;
    sawIn(L, R, 20 * 48000);
    auto v = defaults();
    v[kVoice] = 1; v[kBend] = 1; v[kBRect] = 60; v[kBMud] = 60; v[kBFizz] = 60; v[kBHiss] = 30; v[kBLeak] = 30; v[kBSag] = 30;
    const auto t0 = std::chrono::steady_clock::now();
    render(v, L, R, oL, oR);
    const double sec = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    std::printf("      CPU: 20 s of audio in %.3f s (%.0f x real time on this PC, every bend on)\n", sec, 20.0 / sec);
    check(sec < 2.0, "CPU: comfortably faster than real time");
}

int main()
{
    testBypass();
    testBendOff();
    testCleanShare();
    testThd();
    testHump();
    testLevel();
    testAlias();
    testPrograms();
    testFuzz();
    testCpu();
    std::printf("\n%s: %d failure(s)\n", gFail ? "FAILED" : "ALL PASS", gFail);
    return gFail;
}
