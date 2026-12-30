// What the sound queue reports after a late callback, an empty push, a refill and requests of changing size.
// Needs patches/audio-publication.patch, audio-accounting.patch, audio-progress.patch and audio-pacing.patch in the engine:
// tools/check_runtime.py runs this as soon as host/stretch.hpp has pacing_ms(). No game, audio driver or wall timer.
#include "stretch.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>

// An empty push at the callback must leave the time of the last available
// samples alone. The older ring still has 2304 frames at this point.
static bool empty_push() {
    std::array<std::int16_t, 2 * 4352> data{};
    std::array<std::int16_t, 2048> output{};
    data.fill(1000);
    for (bool empty : {false, true}) {
        ps2sound::SoundPipe pipe;
        pipe.push(data.data(), 4352, 1.);
        pipe.frame(1.);
        pipe.render(output.data(), 1024, 1.);
        pipe.render(output.data(), 1024, 1. + 1024./48000);
        const double now = 1. + 2048./48000;
        if (empty) pipe.push(data.data(), 0, now);
        if (pipe.queued_ms() != 48.) return false;
        pipe.render(output.data(), 1024, now);
        const auto stats = pipe.stats();
        std::printf("empty push %d: tempo %.6f, %llu frames played\n", empty, pipe.tempo(),
                    static_cast<unsigned long long>(stats.played));
        if (pipe.tempo() != .2 || stats.played != 3072 || stats.dropped || stats.dry) return false;
    }
    return true;
}

// A late callback can consume the last partial WSOLA window with the
// nominal search position ahead of the actual end of the stream.
static bool exhausted_queue(bool rewind, int refill, int during = -1) {
    ps2sound::SoundPipe pipe;
    std::array<std::int16_t, 64> data{};
    std::array<std::int16_t, 2048> output{};
    unsigned seed = 79;
    int ticks = 0;
    auto now = [&] { return 2. + ticks / 48000.; };
    auto push = [&](int count) {
        for (int i = 0; i < count; i += 32) {
            for (auto &x : data) {
                seed = seed * 1664525u + 1013904223u;
                x = int(seed >> 17) - 16384;
            }
            pipe.push(data.data(), 32, now());
        }
        pipe.frame(now());
    };
    // The overlay runs after the mixer has produced its output. Reproduce
    // a producer write there without changing either thread's implementation.
    static ps2sound::SoundPipe *target;
    static double stamp;
    auto publish = +[](std::int16_t *, std::size_t) {
        std::array<std::int16_t, 64> late{};
        target->push(late.data(), 32, stamp);
    };
    auto render = [&](bool inject = false) {
        target = &pipe;
        stamp = now();
        pipe.render(output.data(), 1024, stamp, inject ? publish : nullptr);
        target = nullptr;
        ticks += 1024;
    };
    push(3712);
    ticks += 800;
    push(800);
    render();
    bool delayed = false;
    int last = -1;
    for (int i = 0; i < 48; ++i) {
        const double queued = pipe.queued_ms() * 48.;
        if (!delayed && queued >= 384. && queued < 512.) {
            delayed = true;
            ticks += 224 * 48;
        }
        render(i == during);
        if (i == during || pipe.queued_ms() <= 0.) {
            last = i;
            break;
        }
    }
    const auto drained = pipe.stats();
    if (!delayed || last < 0 || drained.consumed != 4512 || drained.dropped) return false;
    if (during >= 0) {
        if (last != during || drained.pushed != 4544) return false;
    } else if (pipe.queued_ms() != 0. || drained.pushed != 4512) return false;
    if (refill && during < 0) {
        push(refill);
        render();
        if (pipe.stats().played != drained.played || pipe.stats().consumed != drained.consumed) return false;
    }
    if (std::abs(pipe.queued_ms() * 48. - refill) > 1e-7) return false;
    // The window clock and shutdown fade still use the nominal cursor.
    if (std::abs(pipe.pacing_ms() * 48. - (refill - 16.191858890)) > 1e-6) return false;
    if (rewind) pipe.rewind(now());
    else {
        pipe.flush();
        render();
    }
    const auto end = pipe.stats();
    std::printf("exhausted queue: rewind %d, refill %d, overlay %d, discarded %.3f\n",
                rewind, refill, during >= 0, end.discarded);
    if (end.discarded != refill || end.consumed != drained.consumed ||
        pipe.queued_ms() != 0. || pipe.pacing_ms() != 0.) return false;
    return !refill || during >= 0 || exhausted_queue(rewind, refill, last);
}

// Return to a direct copy in the middle of short device requests. WSOLA
// may resume before its nominal position. Do not count those samples twice.
static bool variable_requests(int batch) {
    ps2sound::SoundPipe pipe;
    constexpr int sizes[] = {1,31,32,127,255,511,512,513,960,1023,1024,1025,2048};
    std::array<std::int16_t,64> data{};
    std::array<std::int16_t,4096> output{};
    unsigned seed=59;
    int ticks=0;
    double consumed=0., discarded=0.;
    for (int i=0; i<4096; ++i) {
        const double now=1.+ticks/48000.;
        if (i%512==48) pipe.rewind(now);
        if (i%512==304) pipe.flush();
        if (i%256<144) {
            for (int j=0; j<batch; j+=32) {
                for (auto &x:data) {
                    seed=seed*1664525u+1013904223u;
                    x=int(seed>>17)-16384;
                }
                pipe.push(data.data(),32,now);
            }
            pipe.frame(now);
        }
        const int request=sizes[(i*7)%std::size(sizes)];
        if (i%256>=40) pipe.render(output.data(),request,now);
        const auto s=pipe.stats();
        if (s.consumed<consumed || s.discarded+1e-8<discarded ||
            std::abs(s.pushed-s.consumed-s.discarded-pipe.queued_ms()*48.)>1e-7) return false;
        consumed=s.consumed;
        discarded=s.discarded;
        ticks+=request;
    }
    const auto s=pipe.stats();
    std::printf("variable requests: batch %d, 4096 checks, %llu accepted, %llu dropped\n",
                batch, (unsigned long long)s.pushed, (unsigned long long)s.dropped);
    return s.stretched && s.dry && s.discarded>0 && s.dropped &&
           s.pushed+s.dropped==16u*144*batch;
}

int main() {
    if (!empty_push()) return 3;
    for (bool rewind : {false, true})
        for (int refill : {0, 32})
            if (!exhausted_queue(rewind, refill)) return 4;
    for (int batch : {800, 960})
        if (!variable_requests(batch)) return 5;
    return 0;
}
