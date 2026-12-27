// Synthetic 48 kHz stereo. No recording, game, device or wall clock required.
#include "stretch.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <stdexcept>
#include <vector>

namespace {
#ifndef PRIME_BLOCKS
#define PRIME_BLOCKS 64
#endif
constexpr int block = 1024, field = 960, rate = 48000, warm = PRIME_BLOCKS;
using Stereo = std::array<std::int16_t, 2>;

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

struct Test {
    ps2sound::SoundPipe pipe;
    int input = 0, output = 0, mismatch = -1;
    bool inverse;
    const int tap_start;

    Stereo signal(unsigned i) const {
        const auto value = [](unsigned n) { return int((n * 7919u) % 31001) - 15500; };
        const auto a = value(i);
        return {std::int16_t(a), std::int16_t(inverse ? -a : a / 2 + value(i*3+17) / 4)};
    }

    static double clock(int t) { return 2. + t / double(rate); }

    void push(int count, int t) {
        require(count % 32 == 0, "partial push");
        std::array<std::int16_t, 64> samples;
        for (int j = 0; j < count; j += 32) {
            for (int i = 0; i < 32; ++i) {
                auto s = signal(input++);
                samples[2*i] = s[0];
                samples[2*i+1] = s[1];
            }
            pipe.push(samples.data(), 32, clock(t));
        }
    }

    void render(int t) {
        std::array<std::int16_t, block * 2> out;
        pipe.render(out.data(), block, clock(t));
        for (int i = 0; i < block; ++i, ++output) {
            const auto s = signal(output);
            if (output >= block && mismatch < 0 && (out[2*i] != s[0] || out[2*i+1] != s[1]))
                mismatch = output;
        }
    }

    Test(bool anti, int depth, int gap, int phase, int priming = warm,
         double limit = 5) : pipe(ps2sound::PipeConfig{true, limit}), inverse(anti),
                             tap_start(priming * block) {
        if (limit > 5) pipe.enable_scale_recovery();
        // Even at 10 ms active per field the rate estimator needs 500 ms
        // of history before it can distinguish a fast producer from startup.
        push(depth - 32 + priming*(block-field), -priming*block);
        for (int i = -priming; i < 0; ++i) {
            const int t = i*block - (i == -2 && gap == 23 ? 96 : 0);
            push(field, t);
            pipe.frame(clock(t));
            const int dt = (i == -2 ? -block : (i+1)*block - (i == -3 && gap == 23 ? 96 : 0)) - t;
            pipe.note_wait((dt - (i == -2 ? gap : std::min(gap, 17))*48) / double(rate));
            render(i*block + phase);
        }
        push(32, 0);
        const auto before = pipe.stats();
        require(output == priming*block && before.played == unsigned(output) && before.consumed == output &&
                !before.stretched && !before.dry && !before.dropped && mismatch < 0 &&
                std::abs(pipe.queued_ms()*48-depth) < 1e-6, "prelude");
        pipe.device_tap.on = pipe.heard_tap.on = true;
    }

    void taps() {
        const auto s = pipe.stats();
        std::vector<std::int16_t> mixed, heard;
        pipe.device_tap.take(mixed);
        pipe.heard_tap.take(heard);
        require(!s.dropped && s.pushed == unsigned(input) && s.played + s.silence == unsigned(output) &&
                heard.size() == 2u*(output-tap_start) && mixed.size() == 2*(s.played-tap_start) &&
                (s.silence || mixed == heard), "tap accounting");
    }
};

int movie(bool anti, bool delay, int gap, int phase) {
    Test x(anti, 4736, gap, phase);
    x.pipe.frame(x.clock(0));
    x.pipe.note_wait((delay ? 2311 : 480) / double(rate));
    int next = delay ? 2348 : field;
    for (int t = phase; t < rate; t += block) {
        while (next <= t) {
            x.push(field, next);
            x.pipe.frame(x.clock(next));
            if (next >= 3*field || !delay) x.pipe.note_wait(.010);
            next = next == 2348 ? 2764 : next == 2764 ? 3*field : next+field;
        }
        x.render(t);
    }
    x.taps();
    const auto stats = x.pipe.stats();
    require(!stats.dry && !stats.silence, "short pause ran dry");
    const bool failed = x.mismatch >= 0 || stats.consumed != stats.played;
    if (failed && phase == 192 && !anti)
        std::printf("gap:%d delay:%d first mismatch:%d shift:%.1f\n",
                    gap, delay, x.mismatch-warm*block, stats.played-stats.consumed);
    return failed;
}

int outage(bool anti, int depth, int phase, std::vector<int> calls) {
    Test x(anti, depth, 21, phase);
    constexpr int refill = 150*48;
    for (auto t : calls) if (t < refill) x.render(t);
    const auto paused = x.pipe.stats();
    int next = refill;
    int t = calls.back() < refill ? calls.back()+field : calls.back();
    for (; t < refill+6*field; t += field) {
        while (next <= t) {
            x.push(next == refill ? field-32 : field, next);
            x.pipe.frame(x.clock(next));
            next += field;
        }
        x.render(t);
    }
    x.taps();
    const auto s = x.pipe.stats();
    require(s.dry == (s.silence != 0) && s.silence >= paused.silence &&
            s.played > paused.played, "failed to restart");
    return s.dry;
}

void rewind_during_slowdown(bool anti, int gap, int phase) {
    Test x(anti, 4736, gap, phase);
    x.pipe.frame(x.clock(0));
    for (int t = phase; t < 2348; t += block) x.render(t);
    const auto paused = x.pipe.stats();
    require(paused.stretched && !paused.dry, "missing stretch before rewind");
    x.pipe.hold_menu_audio(true);
    std::array<std::int16_t, block*2> output;
    for (int n = 0; n < 3; ++n) {
        x.pipe.render(output.data(), block, x.clock(3*block+n*block));
        require(std::all_of(output.begin()+(n ? 0 : 192), output.end(), [](short v){ return !v; }),
                "hold leaked past fade");
    }
    x.pipe.rewind(x.clock(6*block));
    x.pipe.hold_menu_audio(false);
    const auto reset = x.pipe.stats();
    require(x.pipe.queued_ms() == 0 && reset.played == paused.played &&
            std::abs(reset.discarded + paused.consumed - paused.pushed) < 1e-6,
            "wrong rewind position");
    output.fill(-1234);
    for (int n = 0; n < 4; ++n) {
        const auto time = x.clock((7+n)*block);
        x.pipe.push(output.data(), block, time);
        x.pipe.frame(time);
    }
    x.pipe.render(output.data(), block, x.clock(11*block));
    require(std::all_of(output.begin()+192, output.end(), [](short v){return v == -1234;}) &&
            x.pipe.stats().consumed == paused.consumed + block && !x.pipe.stats().dry,
            "wrong audio after rewind");
}
}

#ifndef REFILL_TEST
int main() {
    for (bool anti : {false,true}) {
        int clean = 0, delayed = 0, edge = 0, burst = 0;
        for (int gap : {10,21,23})
            for (int phase : {96,144,192,240,288}) {
                clean += movie(anti, false, gap, phase);
                delayed += movie(anti, true, gap, phase);
                rewind_during_slowdown(anti, gap, phase);
            }
        for (int depth : {2688,2720,2752})
            for (int phase : {12,31,33}) {
                std::vector<int> calls;
                for (int t = phase; t < 150*48; t += block) calls.push_back(t);
                calls.push_back(calls.back()+block);
                edge += outage(anti, depth, phase, calls);
            }
        for (int depth : {3712,3744,3776})
            for (int end : {149,150,160})
                burst += outage(anti, depth, 48, {48,1440,2400,3360,4320,5280,6240,6768,end*48});
        const int fast = outage(anti, 4736, 48, {48,1080,2112,2832,3552,4272,4992,5712,6432,7152});
        std::printf("anti=%d clean=%d delayed=%d edge=%d burst=%d fast=%d\n",
                    anti, clean, delayed, edge, burst, fast);
    }
}
#endif
