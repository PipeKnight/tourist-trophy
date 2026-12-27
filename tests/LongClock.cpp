// Synthetic 46-second PAL run. Check the same 36 markers as check_movie.
// Times are modeled, with no captured PCM, device traces or game code.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
using Tick = std::int64_t;
constexpr Tick unit = 1000;
constexpr double hz = unit * rate;
constexpr Tick period = unit * field;

void check(bool anti, int phase, int active, int gap, bool delayed) {
    Test x(anti, 4736, 10, phase);
    x.pipe.frame(2.);
    const int origin = x.input;
    Tick deadline = 0, marker = 0, baseline = 0, lo = 0, hi = 0;
    std::array<Tick,36> marker_errors{};
    int next = phase, anchors = 0, resets = 0, before = 0;
    auto until = [&](Tick t) {
        while (next*unit <= t) {
            x.render(next);
            next += block;
        }
    };
    for (int n = 1; n <= 2300; ++n) {
        // Alternate heavier and lighter work. One field can exceed its
        // deadline without resetting the clock. Each push is 32 frames.
        int cost = n % 2 ? active : 64;
        if (n == 763 && gap) cost = gap*48;
        if (n == 833) cost = 402;
        const Tick start = (marker+unit-1)/unit;
        for (int batch = 1; batch <= 30; ++batch) {
            const Tick at = start + 36 + (cost-36)*(batch-1)/29;
            until(at*unit);
            x.push(32,int(at));
        }
        const Tick ready = (start+cost)*unit;
        x.pipe.frame(2.+ready/hz);
        const double steer = std::clamp((x.pipe.queued_ms()-90.)/90.*.02,-.01,.01);
        const Tick delta = Tick(period*(1.+steer));
        if (ready >= deadline+2*delta) {
            ++resets;
            deadline = ready;
        } else deadline += delta;
        marker = std::max(deadline,ready);
        if (n == 832) {
            before = int(std::round(x.pipe.queued_ms()*48));
            if (delayed) marker = ready+2312*unit;
        }
        until(marker);
        x.pipe.note_wait((marker-ready)/hz);
        if (n >= 500 && n < 2300 && n%50 == 0) {
            const Tick error = marker-period*n;
            marker_errors.at(anchors) = error;
            if (!anchors++) baseline = error;
            lo = std::min(lo,error-baseline);
            hi = std::max(hi,error-baseline);
        }
    }
    const auto stats = x.pipe.stats();
    require(anchors == 36 && x.input-origin == 2300*field && !stats.dropped &&
            !resets && stats.pushed == unsigned(x.input), "invalid trajectory");
    std::vector<short> heard, mixed;
    x.pipe.heard_tap.take(heard);
    x.pipe.device_tap.take(mixed);
    require(heard.size() == 2u*(x.output-x.tap_start) && mixed.size() == 2*(stats.played-x.tap_start)
            && (stats.silence || mixed == heard), "tap accounting");
    // Measure the exact source offset, including a shift shared by
    // both the on-time and delayed runs. Check each sample of each anchor.
    int missed = 0, shifted = 0;
    Tick low = 0, high = 0, reference = 0;
    for (int n = 500; n < 2300; n += 50) {
        const int from = origin+n*field;
        int hits = 0, shift = 0;
        const auto first = x.signal(from);
        for (int d = -6000; d <= 6000; ++d) {
            const int pos = from+d-x.tap_start;
            if (heard.at(2*pos) != first[0] || heard.at(2*pos+1) != first[1]) continue;
            int i = 1;
            for (; i < 512; ++i) {
                const auto v = x.signal(from+i);
                if (heard.at(2*(pos+i)) != v[0] || heard.at(2*(pos+i)+1) != v[1]) break;
            }
            if (i == 512) { ++hits; shift = d; }
        }
        missed += hits != 1;
        shifted += shift != 0;
        const Tick value = shift*unit-marker_errors[(n-500)/50];
        if (n == 500) reference = value;
        low = std::min(low,value-reference);
        high = std::max(high,value-reference);
    }
    std::printf("%d %d %d %d %d %d %llu %llu %d %d %d %lld %lld %.6f\n",
        anti,phase,active,gap,delayed,before,(unsigned long long)stats.dry,
        (unsigned long long)stats.silence,x.mismatch < 0 ? -1 : x.mismatch-x.tap_start,
        missed,shifted,(long long)(hi-lo),(long long)(high-low),x.output-stats.consumed);
}
}

int main() {
    for (bool anti : {false,true}) for (int phase : {1,96,192,300,512,768,927,1023})
        for (int active : {240,432,720}) for (int gap : {0,21,23})
            for (bool delayed : {false,true}) check(anti,phase,active,gap,delayed);
}
