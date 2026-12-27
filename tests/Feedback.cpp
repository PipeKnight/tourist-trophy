// Pair a late producer with an on-time one and feed the rendered queue
// depth back into the PAL frame period after two catch-up fields.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
using Tick = std::int64_t;
constexpr Tick unit = 1000, field_time = unit*field;
constexpr double hz = unit*rate;
constexpr int checkpoints = 10;

struct Row { Tick marker; int offset; };
struct Timeline : std::array<Row,checkpoints> {
    int first_diff = -1;
    int returns = 0;
    int end_shift = 0;
    Tick drift() const {
        Tick low = 0, high = 0;
        for (int k = 1; k < checkpoints; ++k) {
            const Tick elapsed = at(k).marker-front().marker;
            const Tick device = unit*(k*50*field+at(k).offset-front().offset);
            low = std::min(low,device-elapsed);
            high = std::max(high,device-elapsed);
        }
        return high-low;
    }
};

Timeline simulate(bool late, bool anti, int gap, int phase, int active) {
    Test x(anti,4736,gap,phase);
    Timeline result{};
    const int origin = x.input;
    int next = phase;
    auto until = [&](Tick t) {
        while (next*unit <= t) {
#ifdef TRACE_COPY
            const auto before = x.pipe.physical();
            const bool copying = x.pipe.copying();
#endif
            x.render(next);
#ifdef TRACE_COPY
            const auto stats = x.pipe.stats();
            require(std::abs(x.input-stats.consumed-x.pipe.queued_ms()*48) < 1e-6,
                    "queue/nominal position");
            if (copying && x.pipe.tempo() == 1) {
                ++result.returns;
                require(!x.pipe.copying() && stats.consumed == x.input-before+block,
                        "wrong audible cursor on return to unity");
            }
            if (!anti && gap == 21 && phase == 96 && (active == 480 || active == 240) &&
                (next < 9000 || copying != x.pipe.copying() || x.mismatch == x.output-block+1))
                std::fprintf(stderr,"late=%d active=%d t=%d head=%d actual=%.0f nominal=%.1f gap=%.2f rate=%.3f copy=%d->%d tempo=%.6f mismatch=%d\n",
                    late,active,next,x.input-x.tap_start,before,x.pipe.queued_ms()*48,x.pipe.gap(),
                    x.pipe.speed(),copying,x.pipe.copying(),x.pipe.tempo(),x.mismatch);
#endif
            next += block;
        }
    };
    auto produce = [&](Tick t) {
        until(t);
        x.push(field,int(t/unit));
        x.pipe.frame(2+t/hz);
    };
    x.pipe.frame(2);
    x.pipe.note_wait((late ? 2311 : 896)/double(rate));
    produce(unit*(late ? 2348 : 960));
    x.pipe.note_wait((late ? 0 : 896)/double(rate));
    produce(unit*(late ? 2764 : 1920));
    x.pipe.note_wait((late ? 52 : 896)/double(rate));
    Tick deadline = 2816*unit;
    int count = 0;
    for (int n = 3; n <= 480; ++n) {
        // Integer sample ticks for push times, 48 MHz timer for deadlines.
        const Tick ready = ((deadline+unit-1)/unit+(n == 3 ? 64 : active))*unit;
        produce(ready);
        const double steer = std::clamp((x.pipe.queued_ms()-90.)/90.*.02,-.01,.01);
        const Tick period = Tick(field_time*(1+steer));
        require(ready < deadline+period, "unmodeled late field");
        deadline += period;
        x.pipe.note_wait((deadline-ready)/hz);
        until(deadline);
        if (n >= 18 && (n-18)%50 == 0) result.at(count++).marker = deadline;
    }
    const auto s = x.pipe.stats();
    require(count == checkpoints && !s.dry && !s.dropped && !s.silence && x.pipe.tempo() == 1,
            "feedback run did not recover");
    result.end_shift = x.output-int(s.consumed);
    if (x.mismatch >= 0) result.first_diff = x.mismatch-x.tap_start;
    std::vector<short> heard, mixed;
    x.pipe.heard_tap.take(heard);
    x.pipe.device_tap.take(mixed);
    require(heard == mixed && heard.size() == 2u*(x.output-x.tap_start), "device taps");
    for (int k = 0; k < checkpoints; ++k) {
        const int from = origin+(18+k*50)*field;
        // Avoid ambiguity from the synthetic signal period. The source is
        // unique within this +/- 125 ms interval. Check both channels.
        int hits = 0;
        for (int delta = -6000; delta <= 6000; ++delta) {
            const int pos = from+delta-x.tap_start;
            bool same = true;
            for (int i = 0; i < 512; ++i) {
                const auto v = x.signal(from+i);
                if (heard.at(2*(pos+i)) != v[0] || heard.at(2*(pos+i)+1) != v[1]) {
                    same = false;
                    break;
                }
            }
            if (same) { ++hits; result[k].offset = delta; }
        }
        require(hits == 1, "missing or ambiguous feedback anchor");
    }
    return result;
}
}

void pair(bool anti, int gap, int phase, int active) {
    const auto base = simulate(false,anti,gap,phase,active);
    const auto late = simulate(true,anti,gap,phase,active);
    Tick low = 0, high = 0, divergence = 0;
    int changed = 0, shifted_base = 0, shifted_late = 0;
    for (int k = 0; k < checkpoints; ++k) {
        const Tick wall = late[k].marker-base[k].marker;
        const int shift = late[k].offset-base[k].offset;
        const Tick difference = shift*unit-wall;
        low = std::min(low,difference);
        high = std::max(high,difference);
        divergence = std::max(divergence,std::abs(wall));
        changed += shift != 0;
        shifted_base += base[k].offset != 0;
        shifted_late += late[k].offset != 0;
    }
    std::printf("%d %d %d %d %lld %lld %d %d %d %lld %lld %d %d %d %d %d %d\n",anti,gap,phase,active,
        (long long)(high-low),(long long)divergence,changed,shifted_base,shifted_late,
        (long long)base.drift(),(long long)late.drift(),base.first_diff,late.first_diff,
        base.end_shift,late.end_shift,base.returns,late.returns);
}

int main(int argc, char**) {
    for (bool anti : {false,true}) for (int gap : {10,21,23})
        if (argc == 1) {
            for (int phase : {96,144,192,240,288}) for (int active : {96,240,480,720})
                pair(anti,gap,phase,active);
        } else {
            // Third callback coincides with the 2348-tick refill at phase
            // 300. The second reaches the 32 ms stall boundary at 512.
            // Gap 23 moves a prelude push 96 ticks earlier.
            for (int phase : {1,48,299,300,301,416,511,512,513,640,768,896,927,959,960,961,1023})
                for (int active : {48,240,480,720,864,928})
                    if (gap != 23 || phase < block-96) pair(anti,gap,phase,active);
        }
}
