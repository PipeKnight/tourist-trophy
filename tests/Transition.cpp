// Check the first genuine crossfade after the virtual device has heard
// consecutive input. Reconstruct the search from the generated samples
// without consulting the ring, the selected position or the fade tables.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
constexpr int hop = 512, reach = 640;
struct Model {
    const Test& x;
    int continuation = warm*block;
    double nominal = warm*block;

    int mono(int i) const {
        const auto v = x.signal(i);
        return v[0]+v[1];
    }

    float similarity(int a, int b, int stride) const {
        double aa = 0, bb = 0, ab = 0;
        float coarse = 0;
        for (int i = 0; i < hop; i += stride) {
            int l = 0, r = 0;
            for (int j = 0; j < stride; ++j) {
                l += mono(a+i+j);
                r += mono(b+i+j);
            }
            aa += double(l)*l;
            bb += double(r)*r;
            if (stride == 4) coarse += float(l)*float(r);
            else ab += double(l)*r;
        }
        return float((stride == 4 ? coarse : ab)/std::sqrt(aa*bb+1e-9));
    }

    int select() const {
        const int center = int(std::floor(nominal));
        const int lo = center-reach, hi = std::min(center+reach,x.input-2*hop);
        require(hi >= lo && continuation+hop <= x.input, "reference search outside input");
        if (x.inverse) return std::clamp(center,lo,hi);
        auto score = [&](int p, int stride) {
            return similarity(continuation,p,stride)-.02f*std::abs(p-center)/reach;
        };
        int coarse = lo;
        float top = -2;
        for (int p = lo; p <= hi; p += 4) {
            const auto v = score(p,4);
            if (v > top) { top = v; coarse = p; }
        }
        int best = -1;
        top = -2;
        for (int p = std::max(lo,coarse-3); p <= std::min(hi,coarse+3); ++p) {
            const auto v = score(p,1);
            if (v > top) { top = v; best = p; }
        }
        if (continuation >= lo && continuation <= hi && score(continuation,1) > top)
            return continuation;
        return best;
    }

    Stereo blend(int a, int b, float corr, int n) const {
        if (a == b) return x.signal(a+n);
        const float in = float(.5-.5*std::cos(std::acos(-1.)*(n+.5)/hop));
        const float r = std::clamp(corr,0.f,1.f);
        const float out = std::sqrt(r*r*in*in+1.f-in*in)-r*in;
        Stereo v{};
        for (int ch = 0; ch < 2; ++ch) {
            const float m = x.signal(a+n)[ch]*out + x.signal(b+n)[ch]*in;
            v[ch] = short(std::clamp(std::lrint(m),-32768L,32767L));
        }
        return v;
    }
};

void check(bool anti, int gap, int phase, int partial, int& different, int& corrected) {
    Test x(anti,4736,gap,phase);
    x.pipe.frame(x.clock(0));
    Model model{x};
    bool copied = false;
    for (int i = 0; i < 4; ++i) {
        const int t = phase+i*block;
        if (i == 3 && partial) x.push(partial,2348);
        const int audible = x.output;
        x.render(t);
        const auto tempo = x.pipe.tempo();
        const auto stats = x.pipe.stats();
        const auto& reader = x.pipe.reader();
        std::vector<short> heard, mixed;
        x.pipe.heard_tap.take(heard);
        x.pipe.device_tap.take(mixed);
        require(heard == mixed && heard.size() == 2*block && !stats.dry && !stats.silence &&
                !stats.dropped && stats.played == unsigned(x.output), "tap, stats or starvation");
        require(reader.copying() == (i < 3 && tempo < 1), "wrong transition");
        if (tempo == 1) {
            require(!copied && i < 2, "unexpected return to unity");
            model.nominal = model.continuation = x.output;
        } else {
            for (int j = 0; j < 2; ++j) {
                const int old = model.continuation;
                const int best = model.select();
                const int a = j == 0 ? audible : old;
                const float corr = model.similarity(a,best,1);
                const float stale = model.similarity(old,best,1);
                bool stale_changed = false, shift_changed = false;
                if (i == 3) {
                    for (int n = 0; n < hop; ++n) {
                        const auto expected = model.blend(a,best,corr,n);
                        const int pos = 2*(j*hop+n);
                        require(heard[pos] == expected[0] && heard[pos+1] == expected[1],
                                "crossfade PCM mismatch");
                        stale_changed |= expected != model.blend(a,best,stale,n);
                        shift_changed |= expected != model.blend(a,best+1,corr,n);
                    }
                    require(shift_changed, "one-frame shift accepted");
                    if (!j) {
                        require(copied, "missing copy before transition");
                        different += a != old;
                        corrected += stale_changed;
                    }
                }
                model.continuation = best+hop;
                model.nominal += hop*tempo;
            }
            copied = reader.copying();
            require(reader.search_cursor() == model.continuation, "search history mismatch");
        }
        if (i < 3) require(x.mismatch == -1, "copy prefix mismatch");
        require(stats.consumed == model.nominal && reader.position() == model.nominal &&
                std::abs(x.pipe.queued_ms()*48-(x.input-model.nominal)) < 1e-6,
                "nominal cursor or queue mismatch");
    }
}
}

int main() {
    int different = 0, corrected = 0;
    for (bool anti : {false,true}) for (int gap : {10,21,23})
        for (int phase : {96,144,192,240,288}) for (int partial : {0,32,480,928,960})
            check(anti,gap,phase,partial,different,corrected);
    std::printf("150 transitions, %d divergent cursors, %d changed by stale correlation, 300 shifted windows rejected\n",
                different,corrected);
    require(different >= 75 && corrected > 0, "missing transition controls");
}
