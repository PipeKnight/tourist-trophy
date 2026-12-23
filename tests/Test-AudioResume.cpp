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

int main() {
    for (int hz : {50, 60})
        for (bool stretch : {false, true})
            if (!check(hz, stretch)) return 1;
    int failed = 0;
    for (int block : {256, 480, 512, 1024})
        for (int phase = 0; phase < block; phase += block / 8)
            if (!movie_jitter(block, phase)) ++failed;
    return failed ? 1 : 0;
}
