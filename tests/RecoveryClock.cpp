// Both PAL stalls on a 48 MHz virtual clock. Only the pause durations
// come from the incident. All producer, device and timer phases are modeled.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
using Tick = std::int64_t;
constexpr Tick sample = 1000, us = 48, period = field * sample;
constexpr double hz = sample * rate;

void run(bool anti, int phase, int active, bool early, int excluded, int limit, int pause) {
    Test x(anti, 4736, 10, phase, warm, limit/100.);
    // Reduce before multiplying. Unsigned overflow in the earlier signal
    // produced two identical 512-frame antiphase snippets near field 1050.
    const auto signal = [&](int pos) { return x.signal(pos % 31001); };
    x.pipe.frame(2.);
    const int origin = x.input;
    Tick marker = 0, deadline = 0;
    std::array<Tick,36> marks{};
    int next = phase, resets = 0, depth = 0, last_slow = 0;
    auto until = [&](Tick t, int n) {
        while (next*sample <= t) {
            std::array<short,2*block> out;
            x.pipe.render(out.data(),block,x.clock(next));
            x.output += block;
            if (x.pipe.tempo() != 1.) last_slow = n;
            next += block;
        }
    };
    for (int n = 1; n <= 2300; ++n) {
        const Tick start = marker;
        int cost = n % 2 ? active : 64;
        if (n == 763) cost = 21*48;
        if (n == 833) cost = 402;
        Tick ready = 0;
        for (int j = 0; j < 30; ++j) {
            Tick t = start + (36+(cost-36)*j/29)*sample;
            if (n == 1545) t = start+(760+25747*j/29)*us;
            if (n == 1546) {
                const Tick sixth = start+1189*us;
                t = j <= 5 ? sixth-(5-j)*60*us : sixth+(115122+211*(j-6)/23)*us;
            }
            if (n == 1547) t = start+(958+6516*j/29)*us;
            until(t,n);
            std::array<short,64> data;
            for (int i = 0; i < 32; ++i) {
                const auto s = signal(x.input++);
                data[2*i] = s[0];
                data[2*i+1] = s[1];
            }
            x.pipe.push(data.data(),32,2.+t/hz);
            if (n == 1546 && j == 5) depth = int(std::round(x.pipe.queued_ms()*48));
            ready = t;
        }
        until(ready,n);
        x.pipe.frame(2.+ready/hz);
        const double steer = std::clamp((x.pipe.queued_ms()-90.)/90.*.02,-.01,.01);
        const Tick delta = Tick(period*(1.+steer));
        if (ready >= deadline+2*delta) {
            require(n == 1546 || n == 1547, "unexpected clock reset");
            deadline = ready;
            ++resets;
        } else deadline += delta;
        marker = std::max(deadline,ready);
        if (n == 832 && early) marker = ready+2312*sample;
        // Same early reset and same total pause for all three cases.
        // Only time up to note_wait counts as excluded. Tap locks, WAV
        // writes and descheduling after note_wait count as active time.
        if (n == 1546) marker += pause*us;
        until(marker,n);
        require(x.pipe.queued_ms() <= 270, "device stopped");
        const Tick waited = n == 1546 ? pause*us*excluded/2 : marker-ready;
        x.pipe.note_wait(waited/hz);
        if (n >= 500 && n < 2300 && n%50 == 0) marks[(n-500)/50] = marker;
    }
    const auto stats = x.pipe.stats();
    require(resets == 2 && !stats.dropped && stats.pushed == unsigned(x.input)
            && x.input-origin == 2300*field && stats.played+stats.silence == unsigned(x.output)
            && stats.slowest >= 100./limit-1e-8, "timing or sample counts");
    std::vector<short> mixed, heard;
    x.pipe.device_tap.take(mixed);
    x.pipe.heard_tap.take(heard);
    require(heard.size() == 2u*(x.output-x.tap_start) && mixed.size()+2*stats.silence == heard.size()
            && (stats.silence || mixed == heard), "bad tap lengths or data");
    require(last_slow < 2250 && stats.consumed == int(stats.consumed), "slow tail");
    for (int i = 1; i <= 8192; ++i) {
        const auto s = signal(int(stats.consumed)-i);
        for (int ch : {0,1})
            require(mixed.at(mixed.size()-2*i+ch) == s[ch] &&
                    heard.at(heard.size()-2*i+ch) == s[ch], "displaced tail");
    }
    std::printf("%d %d %d %d %d %d %d %d %d %llu %llu %d %d", anti,phase,active,early,
                excluded,limit,pause,depth,resets,(unsigned long long)stats.dry,
                (unsigned long long)stats.silence,last_slow,x.output-int(stats.consumed));
    for (int i = 0; i < 36; ++i) {
        const int from = origin+(500+50*i)*field;
        const auto first = signal(from);
        // Search independently: a restart may follow the 1550 anchor.
        // Stay within one period of the synthetic signal.
        auto locate = [&](const std::vector<short>& tap) {
            int hits = 0, shift = 0;
            for (int d = -4096; d <= 24000; ++d) {
                const int pos = from+d-x.tap_start;
                if (tap.at(2*pos) != first[0] || tap.at(2*pos+1) != first[1]) continue;
                int j = 0;
                for (; j < 512; ++j) {
                    const auto s = signal(from+j);
                    if (tap.at(2*(pos+j)) != s[0] || tap.at(2*(pos+j)+1) != s[1]) break;
                }
                if (j == 512) { ++hits; shift = d; }
            }
            return hits == 1 ? shift : hits ? -99998 : -99999;
        };
        std::printf(" %lld:%d:%d", (long long)marks[i],locate(mixed),locate(heard));
    }
    std::puts("");
}
}

int main() {
    for (bool anti : {false,true}) for (int phase : {1,96,192,300,512,768,927,1023})
        for (int active : {240,720}) for (bool early : {false,true})
            for (int excluded : {0,1,2}) for (int limit : {500,600,800})
                for (int pause : {150000,224632}) {
                    try {
                        run(anti,phase,active,early,excluded,limit,pause);
                    } catch (const std::exception& e) {
                        std::fprintf(stderr,"%d %d %d %d %d %d %d: %s\n",anti,phase,
                                     active,early,excluded,limit,pause,e.what());
                        return 1;
                    }
                }
}
