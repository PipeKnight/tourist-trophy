// Replay a stopped and restarted device in virtual time. Old sound is
// positive, current sound negative. No game, audio driver or wall timer.
#include "stretch.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>

static bool check(int hz, bool stretch) {
    ps2sound::PipeConfig config;
    config.stretch = stretch;
    ps2sound::SoundPipe pipe(config);
    std::array<std::int16_t, 1920> data{}, output{};
    const auto block = ps2sound::kRate / hz;
    double time = 0;
    auto push = [&](std::int16_t value) {
        data.fill(value);
        time += 1.0 / hz;
        pipe.push(data.data(), block, time);
        pipe.frame(time);
    };
    for (int i = 0; i < 6; ++i) push(10000);
    pipe.render(output.data(), block, time);
    if (output[block] <= 0) return false;
    for (int i = 0; i < hz; ++i) push(10000);
    if (!pipe.full() || !pipe.stats().dropped) return false;
    pipe.flush();
    pipe.render(output.data(), block, time);
    const auto reset = pipe.stats();
    if (pipe.full() || reset.discarded < 24000 || reset.consumed != block ||
        reset.consumed + reset.discarded != reset.pushed) return false;
    pipe.reset_cadence();
    for (int i = 0; i < 4; ++i) push(-10000);
    for (int i = 0; i < hz * 2; ++i) {
        pipe.render(output.data(), block, time);
        if (output[block] >= 0 || pipe.queued_ms() > 100) return false;
        push(-10000);
    }
    const auto end = pipe.stats();
    std::printf("%d Hz stretch %d: %.0f discarded, %.0f consumed, %.1f ms queued\n",
                hz, stretch, end.discarded, end.consumed, pipe.queued_ms());
    return end.discarded == reset.discarded && end.dropped == reset.dropped &&
           end.dry == reset.dry && std::abs(end.consumed - end.played) < 1;
}

// Old timeline positive, new timeline negative. A failed load resumes the
// original queue. A successful load must cut before the *first* new push,
// even if no device callback runs until several pushes later.
enum class Load { failed, normal, late_callback, outage };

static bool quick_load(int hz, bool stretch, Load mode) {
    const bool success = mode != Load::failed;
    ps2sound::PipeConfig config;
    config.stretch = stretch;
    ps2sound::SoundPipe pipe(config);
    std::array<std::int16_t, 1920> data{}, output{};
    const int block = ps2sound::kRate / hz;
    double time = 0;
    const auto push = [&](int value) {
        data.fill(static_cast<std::int16_t>(value));
        time += 1.0 / hz;
        pipe.push(data.data(), block, time);
        pipe.frame(time);
    };
    for (int i = 0; i < 6; ++i) push(10000);
    pipe.render(output.data(), block, time);
    if (output[block] != 10000) return false;
    pipe.hold_menu_audio(true);
    for (int i = 0; i < hz / 2; ++i) {
        time += 1.0 / hz;
        pipe.render(output.data(), block, time);
        if (std::any_of(output.begin() + (i ? 0 : 192), output.begin() + 2 * block,
                        [](auto x) { return x != 0; })) return false;
    }
    if (success) pipe.rewind(time);
    else pipe.reset_cadence();
    pipe.hold_menu_audio(false);
    if (mode == Load::outage) {
        // A genuine outage after restoration must not be hidden as a pause.
        pipe.render(output.data(), block, time + 0.150);
        return pipe.stats().dry == 1 && pipe.stats().silence == static_cast<unsigned>(block);
    }
    const int refill = success ? (hz == 50 ? 4 : 5) : 0;
    for (int i = 0; i < refill; ++i) {
        push(-1000 - i);
        if (i + 1 < refill && mode != Load::late_callback) {
            pipe.render(output.data(), block, time);
            if (output[block]) return false;
        }
    }
    pipe.render(output.data(), block, time);
    const auto stats = pipe.stats();
    return output[block] == (success ? -1000 : 10000) &&
           stats.priming == static_cast<unsigned>(mode == Load::normal ? (refill - 1) * block : 0) &&
           stats.discarded == (success ? 5 * block : 0) && stats.consumed == 2 * block &&
           !stats.dropped && !stats.dry && !stats.silence && !stats.stretched;
}

// A 38 ms frame followed by two short frames still leaves enough sound
// for the next callback. It must not move all subsequent movie samples.
static bool movie_jitter(int block, int phase) {
    ps2sound::SoundPipe pipe({});
    constexpr int frame = ps2sound::kRate / 60;
    std::array<std::int16_t, 2 * frame> data{};
    std::array<std::int16_t, 2048> output{};
    int next = 0, written = 0;
    const auto sample = [](int offset) { return static_cast<std::int16_t>(offset % 31000); };
    bool exact = true;
    for (int t = phase; t < 3 * ps2sound::kRate; t += block) {
        while (next <= t) {
            for (int i = 0; i < frame; ++i)
                data[2*i] = data[2*i+1] = sample(written++);
            pipe.push(data.data(), frame, next / 48000.);
            pipe.frame(next / 48000.);
            int interval = frame;
            if (next == ps2sound::kRate) interval = 1815;
            if (next == ps2sound::kRate + 1815) interval = 392;
            if (next == ps2sound::kRate + 2207) interval = 193;
            pipe.note_wait(std::max(interval - 400, 0) / 48000.);
            next += interval;
        }
        pipe.render(output.data(), block, t / 48000.);
        const int start = static_cast<int>(pipe.stats().played) - block;
        if (start >= ps2sound::kRate / 2)
            for (int i = 0; i < block; ++i)
                exact &= output[2*i] == sample(start+i) && output[2*i+1] == sample(start+i);
    }
    const auto stats = pipe.stats();
    std::printf("movie block %d phase %d: %llu stretched, %.1f ms queued\n",
                block, phase, static_cast<unsigned long long>(stats.stretched), pipe.queued_ms());
    return exact && !stats.stretched && !stats.dropped && !stats.dry && stats.played > 2 * ps2sound::kRate;
}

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
    for (int hz : {50, 60})
        for (bool stretch : {false, true}) {
            if (!check(hz, stretch)) return 1;
            for (auto mode : {Load::failed, Load::normal, Load::late_callback, Load::outage})
                if (!quick_load(hz, stretch, mode)) return 2;
        }
    int failed = 0;
    for (int block : {256, 480, 512, 1024})
        for (int phase = 0; phase < block; phase += block / 8)
            if (!movie_jitter(block, phase)) ++failed;
    return failed ? 1 : 0;
}
