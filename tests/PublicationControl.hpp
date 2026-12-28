// Send the same single-threaded requests to the original and revised pipes.
// Both implementations run in this process, so compare the samples directly.
#pragma once
#include "baseline.hpp"
#include "stretch.hpp"
#include <algorithm>
#include <stdexcept>

class ComparePipe : public ps2sound::SoundPipe {
    using Revised = ps2sound::SoundPipe;
    baseline::SoundPipe control;
    std::vector<std::int16_t> reference;

public:
    explicit ComparePipe(const ps2sound::PipeConfig &c)
        : Revised(c), control({c.stretch, c.max_ratio, c.target_ms, c.pace_ms,
                               c.pace_stretch_ms, c.restart_ms}) {}
    void hold_menu_audio(bool hold) {
        control.hold_menu_audio(hold);
        Revised::hold_menu_audio(hold);
    }
    void rewind(double now) {
        control.rewind(now);
        Revised::rewind(now);
    }
    void note_wait(double seconds) {
        control.note_wait(seconds);
        Revised::note_wait(seconds);
    }
    void frame(double now) {
        control.frame(now);
        Revised::frame(now);
    }
    void push(const std::int16_t *data, std::size_t n, double now) {
        control.push(data,n,now);
        Revised::push(data,n,now);
    }
    void render(std::int16_t *data, std::size_t n, double now) {
        reference.resize(2*n);
        control.render(reference.data(),n,now);
        Revised::render(data,n,now);
        const auto a = control.stats();
        const auto b = stats();
        if (!std::equal(reference.begin(),reference.end(),data) ||
            control.tempo()!=tempo() || control.queued_ms()!=queued_ms() ||
            a.pushed!=b.pushed || a.dropped || b.dropped || a.played!=b.played ||
            a.silence!=b.silence || a.dry!=b.dry || a.stretched!=b.stretched ||
            a.at_cap!=b.at_cap || a.consumed!=b.consumed || a.slowest!=b.slowest ||
            a.first!=b.first || a.last!=b.last || a.discarded!=b.discarded || a.priming!=b.priming)
            throw std::runtime_error("publication change affected uninterrupted playback");
    }
};
