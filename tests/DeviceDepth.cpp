// Compare the packaged clock fix with a reporting-only change on the
// 1024-frame SDL path. Both timelines run on the same virtual clock.
#include "baseline.hpp"
#include "stretch.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <stdexcept>
#include <vector>

namespace {
void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}
using Sample = std::int16_t;
constexpr int block=1024, rate=48000;

struct Pair {
    baseline::SoundPipe before;
    ps2sound::SoundPipe after;
    int ticks=0;
    unsigned seed=79;
    double time() const { return 2.+ticks/double(rate); }
    explicit Pair(int ratio) : before({true,double(ratio)}), after({true,double(ratio)}) {
        before.device_tap.on=after.device_tap.on=true;
        before.heard_tap.on=after.heard_tap.on=true;
        if (ratio==8) {
            before.enable_scale_recovery();
            after.enable_scale_recovery();
        }
    }

    void push(int n) {
        std::array<Sample,64> data;
        for (int j=0;j<n;j+=32) {
            for (auto &x:data) {
                seed=seed*1664525u+1013904223u;
                x=int(seed>>17)-16384;
            }
            before.push(data.data(),32,time());
            after.push(data.data(),32,time());
            bounds();
        }
        before.frame(time());
        after.frame(time());
        bounds();
    }
    void bounds() const {
        const auto a=before.stats();
        const auto b=after.stats();
        require(before.full()==after.full() && before.tempo()==after.tempo(),"feedback changed");
        require(std::max(0.,before.queued_ms())==after.queued_ms(),"unexpected queue");
        require(b.consumed>=0 && b.discarded>=0 && b.consumed+b.discarded<=b.pushed+1e-6,
                "accounting exceeds input");
        require(a.pushed==b.pushed && !a.dropped && !b.dropped && a.played==b.played &&
                a.stretched==b.stretched && a.silence==b.silence && a.dry==b.dry &&
                a.at_cap==b.at_cap && a.slowest==b.slowest && a.priming==b.priming,"counter changed");
    }
    void render() {
        std::array<Sample,2*block> a,b;
        before.render(a.data(),block,time());
        after.render(b.data(),block,time());
        require(a==b,"device PCM changed");
        bounds();
        ticks+=block;
    }
    void taps() {
        std::vector<Sample> a,b;
        before.device_tap.take(a);
        after.device_tap.take(b);
        require(!a.empty() && a==b,"mixed PCM changed");
        a.clear(); b.clear();
        before.heard_tap.take(a);
        after.heard_tap.take(b);
        require(!a.empty() && a==b,"heard PCM changed");
    }
};

int run(int ratio,int depth,int phase,int pause,int reset,int batch) {
    Pair p(ratio);
    // Prime, let one device block play, then suspend the producer.
    p.push(depth+block-batch);
    p.ticks+=batch;
    p.push(batch);
    p.ticks+=phase;
    p.render();
    require(p.before.stats().played==block && std::abs(p.before.queued_ms()*48.-depth)<1e-6,
            "initial queue");
    bool delayed=false;
    for (int i=0;i<48;++i) {
        const double q=p.before.queued_ms()*48.;
        if (pause && !delayed && q>=384. && q<512.) {
            delayed=true;
            p.ticks+=pause*48;
        }
        p.render();
        if (p.before.queued_ms()<0.) {
            const auto stats=p.before.stats();
            require(stats.consumed>stats.pushed && p.after.stats().consumed==stats.pushed,
                    "negative depth without overcount");
            if (reset>2) {
                // A 32-frame refill cannot restart playback. None of it
                // belongs to the stretch that finished before this write.
                const auto prior=p.after.stats();
                p.push(32);
                p.render();
                require(p.after.stats().played==prior.played,"unexpected restart");
                if (p.after.stats().consumed!=prior.consumed) {
                    std::fprintf(stderr,"silent refill charged %.9f frames\n",
                                 p.after.stats().consumed-prior.consumed);
                    return 2;
                }
            }
            if (reset==1 || reset==3) {
                p.before.rewind(p.time());
                p.after.rewind(p.time());
            } else if (reset==2 || reset==4) {
                p.before.flush();
                p.after.flush();
                p.render();
            }
            if (reset) {
                require((reset>2 || p.before.stats().discarded<0) &&
                        p.after.stats().discarded==(reset>2?32:0),
                        "wrong reset accounting");
                p.bounds();
            }
            for (int j=0;j<20;++j) {
                p.push(batch);
                p.render();
            }
            p.taps();
            return 1;
        }
        if (p.before.stats().dry) break;
    }
    p.taps();
    return 0;
}
}

int main() {
#ifdef DEPTH_CONTROL
    return run(5,3488,0,224,3,800)==2 ? 42 : 1;
#else
    constexpr int expected[]={0,69,153,0,71,154,0,60,111,0,54,98};
    int index=0;
    for (int ratio:{5,8}) for (int batch:{800,960}) for (int pause:{0,224,420}) {
        int tested=0, negatives=0;
        for (int phase:{0,192,672}) for (int depth=3328;depth<=6464;depth+=32) {
            const int result=run(ratio,depth,phase,pause,0,batch);
            ++tested;
            if (!result) continue;
            if (!negatives) std::printf("first depth=%d phase=%d\n",depth,phase);
            ++negatives;
            for (int reset:{1,2,3,4}) require(run(ratio,depth,phase,pause,reset,batch)==1,"repeat");
        }
        std::printf("ratio %d batch %d device delay %d ms: %d/%d negative, %d resets; PCM exact\n",
                    ratio,batch,pause,negatives,tested,4*negatives);
        require(tested==297 && negatives==expected[index++],"negative depth control");
    }
#endif
}
