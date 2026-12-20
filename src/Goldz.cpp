// Goldz.cpp - Goldz: a transparent overdrive with a clean blend and a mid-hump voice, an insert effect for standalone
// MPCs, modelled on the well-known gold overdrive pedal.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/goldz_engine.h (signal flow in its header), the parameter list in src/goldz_params.h, the
// defaults / settings map / factory programs in src/goldz_map.h (shared with the tests). This file feeds the engine and
// formats the values for the screen.
//
// Threads (the MoodRing 0.1.3 way): Goldz never calls the host (the exception: a short report after a preset pick, see gc_preset_report.h), never writes its own parameters and starts no threads.
// prepare() / reset() can arrive on the UI thread while process() runs (host contract), so they only raise a flag and
// the engine is reset at the start of the next block, on the audio thread. The lamp is drawn by the skin straight from
// the footswitch parameter.
//
// MIDI: effects get none on the MPC, and this one has none.

#include "mpc_plugin.h"
#include "gc_preset_report.h"   // the MPC's knobs follow a preset pick
#include "goldz_engine.h"
#include "goldz_map.h"
#include "goldz_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace gld;

class Goldz : public mpc::Plugin
{
public:
    Goldz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        knob("level", "Level", kLevel);
        // the pedal face
        knob("gain", "Gain", kGain);
        knob("treble", "Treble", kTreble);
        knob("output", "Output", kOutput);
        sw("engage", "Engage", kEngage);
        // ours, on the deck
        knob("blend", "Blend", kBlend);
        knob("tone", "Tone", kTone);
        addParam(choiceParam("clip", "Clip", { "Germanium", "Silicon", "LED" }, (int)kDef[kClip]));
        knob("bass", "Bass", kBass);
        sw("voice", "Voice", kVoice);
        knob("tight", "Tight", kTight);
        knob("mix", "Mix", kMix);
        sw("headroom", "Headroom", kHeadroom);
        // BENT page: circuit bends on the pedal's board. Plugin-only; inert while Bend is down.
        knob("b_sag", "Sag", kBSag);          // a tired battery: the rail droops under a hard hit
        knob("b_fizz", "Fizz", kBFizz);       // the op-amp rings on its rail
        knob("b_rect", "Rect", kBRect);       // a rectifier on the output: the octave up
        knob("b_leak", "Leak", kBLeak);       // a leaky coupling cap: the sound chokes in the gaps
        knob("b_mud", "Mud", kBMud);          // a fat cap lets the lows ride in
        knob("b_hiss", "Hiss", kBHiss);       // a noisy transistor
        addParam(choiceParam("b_diode", "Diode", { "Stock", "Flip", "Open" }, 0));   // the clip diodes' wiring
        addParam(boolParam("b_bend", "Bend", false));                                // the master toggle: down = stock
        if (numParams() != kNumParams) mpc::log("Goldz: parameter count mismatch");
        addPrograms();
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { engine_.prepare((float)newFs); resetPending_.store(false); }
        if (resetPending_.exchange(false, std::memory_order_acq_rel)) engine_.reset();

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        engine_.set(toSettings(v));

        const int n = ctx.numFrames;
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, n);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[40];
        const int iv = (int)std::lround(v);
        auto pct = [&](float x) { std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(x / 127.0f * 100.0f)); return std::string(buf); };
        switch (index)
        {
            case kLevel:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)gld::levelDb(v)); out = buf; return true;
            case kGain: case kTone: case kTight: case kMix:
                out = pct(v); return true;
            case kOutput:
                std::snprintf(buf, sizeof buf, "%+.0f dB", (double)gld::outDb(v)); out = buf; return true;
            case kTreble:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)gld::trebleDb(v)); out = buf; return true;
            case kBass:
                std::snprintf(buf, sizeof buf, "%+.1f dB", (double)gld::bassDb(v)); out = buf; return true;
            case kBlend:
            {
                const int b = (int)std::lround((v - 64.0f) / 64.0f * 100.0f);
                if (b == 0) out = "Pedal"; else { std::snprintf(buf, sizeof buf, "%+d %%", b); out = buf; }
                return true;
            }
            case kBSag: case kBFizz: case kBRect: case kBLeak: case kBMud: case kBHiss:
                if (iv <= 0) { out = "Off"; return true; }
                out = pct(v); return true;
            default: break;
        }
        if (index < kNumParams && param(index).kind == mpc::Param::Kind::Float)
        {
            std::snprintf(buf, sizeof buf, "%d", iv);
            out = buf; return true;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Goldz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('G', 'l', 'd', 'z');   // == "uid" in plugin.json
        i.version = 1030;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    void addPrograms()
    {
        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    gld::Engine engine_;
    std::atomic<double> pendingFs_{ 48000.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Goldz)
