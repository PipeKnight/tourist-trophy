// Exercise the diagnostic call site separately from the shipping window code.
#include "stretch.hpp"
#include <algorithm>
#include <array>
#include <barrier>
#include <cstdio>
#include <thread>
#include <vector>

int main() {
    ps2sound::SoundPipe pipe({false});
    std::vector<std::int16_t> input(2 * 32768, 1234);
    std::array<std::int16_t, 2048> out{};
    pipe.push(input.data(), 32768, 0.);
    pipe.render(out.data(), 1024, .02);
    pipe.hold_menu_audio(true);
    std::barrier start(2);
    std::thread producer([&] {
        start.arrive_and_wait();
        for (int i = 0; i < 4096; ++i)
            pipe.push(input.data(), 32, .03 + i / 1500.);
    });
    start.arrive_and_wait();
    bool ok = true;
    for (int i = 0; i < 4096; ++i) {
        pipe.render(out.data(), 1024, .03 + i * 1024. / 48000.);
#if ALL_STATS
        const auto s = pipe.stats();
#else
        const auto s = pipe.device_stats();
#endif
        ok &= s.played == 1024 && s.consumed == 1024 && !s.dry && !s.silence && !s.at_cap && !s.stretched;
    }
    producer.join();
    const auto totals = pipe.stats();
    if (!ok || totals.pushed != 32768 || totals.dropped != 131072 || totals.played != 1024) return 1;
    pipe.hold_menu_audio(false);
    for (int i = 1; i < 32; ++i) {
        pipe.render(out.data(), 1024, 90. + i * 1024. / 48000.);
        const auto s = pipe.device_stats();
        if (s.played != (i + 1) * 1024u || s.consumed != s.played || s.dry || s.silence ||
            !std::all_of(out.begin()+192, out.end(), [](auto v) { return v == 1234; })) return 2;
    }
    std::puts("4096 device snapshots and 131072 rejected frames passed");
}
