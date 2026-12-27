// Both PAL stalls on a 48 MHz virtual clock. Only the pause durations
// come from the incident. All producer, device and timer phases are modeled.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
using Tick = std::int64_t;
constexpr Tick sample = 1000, us = 48, period = field * sample;
constexpr double hz = sample * rate;

void run(bool anti, int phase, int active, bool early, bool excluded, int limit, int pause) {
    Test x(anti, 4736, 10, phase, warm, limit/100.);
    x.pipe.frame(2.);
    const int origin = x.input;
    Tick marker = 0, deadline = 0;
    std::array<Tick,36> marks{};
    int next = phase, resets = 0, depth = 0, last_slow = 0;
    auto until = [&](Tick t, int n) {
        while (next*sample <= t) {
            x.render(next);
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
                const auto s = x.signal(x.input++);
                data[2*i] = s[0];
                data[2*i+1] = s[1];
            }
            x.pipe.push(data.data(),32,2.+t/hz);
            if (n == 1546 && j == 5) depth = int(std::round(x.pipe.queued_ms()*48));
            ready = t;
        }
        // Bracket the unknown call to frame(): pause entirely before
        // frame(), or after the reset and fully charged to note_wait().
        if (n == 1546 && !excluded) ready += pause*us;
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
        if (n == 1546 && excluded) marker += pause*us;
        until(marker,n);
        require(x.pipe.queued_ms() <= 270, "device stopped");
        x.pipe.note_wait((marker-ready)/hz);
        if (n >= 500 && n < 2300 && n%50 == 0) marks[(n-500)/50] = marker;
    }
    const auto stats = x.pipe.stats();
    require(resets == 1+int(excluded) && !stats.dropped && stats.pushed == unsigned(x.input)
            && x.input-origin == 2300*field && stats.played+stats.silence == unsigned(x.output)
            && stats.slowest >= 100./limit-1e-8, "timing or sample counts");
    std::vector<short> mixed, heard;
    x.pipe.device_tap.take(mixed);
    x.pipe.heard_tap.take(heard);
    require(heard.size() == 2u*(x.output-x.tap_start) && mixed.size()+2*stats.silence == heard.size()
            && (stats.silence || mixed == heard), "bad tap lengths or data");
    require(last_slow < 2250 && stats.consumed == int(stats.consumed), "slow tail");
    for (int i = 1; i <= 8192; ++i) {
        const auto s = x.signal(int(stats.consumed)-i);
        for (int ch : {0,1})
            require(mixed.at(mixed.size()-2*i+ch) == s[ch] &&
                    heard.at(heard.size()-2*i+ch) == s[ch], "displaced tail");
    }
    std::printf("%d %d %d %d %d %d %d %d %d %llu %llu %d %d", anti,phase,active,early,
                excluded,limit,pause,depth,resets,(unsigned long long)stats.dry,
                (unsigned long long)stats.silence,last_slow,x.output-int(stats.consumed));
    for (int i = 0; i < 36; ++i) {
        const int from = origin+(500+50*i)*field;
        const auto first = x.signal(from);
        int hits = 0, shift = 0;
        // Stay within one period of the test signal. Inspect all 512
        // stereo frames in the device and mix at each candidate match.
        for (int d = -4096; d <= 24000; ++d) {
            const int pos = from+d-x.tap_start;
            if (heard.at(2*pos) != first[0] || heard.at(2*pos+1) != first[1]) continue;
            const int mix = pos-(i >= 21 ? int(stats.silence) : 0);
            int j = 0;
            for (; j < 512; ++j) {
                const auto s = x.signal(from+j);
                if (heard.at(2*(pos+j)) != s[0] || heard.at(2*(pos+j)+1) != s[1] ||
                    mixed.at(2*(mix+j)) != s[0] || mixed.at(2*(mix+j)+1) != s[1]) break;
            }
            if (j == 512) { ++hits; shift = d; }
        }
        require(hits == 1 || (!hits && i == 21), "ambiguous or missing anchor");
        std::printf(" %lld:%d", (long long)marks[i],hits ? shift : -99999);
    }
    std::puts("");
}
}

int main() {
    for (bool anti : {false,true}) for (int phase : {1,96,192,300,512,768,927,1023})
        for (int active : {240,720}) for (bool early : {false,true})
            for (bool excluded : {false,true}) for (int limit : {500,525,550,600,800})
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
