// Transition from direct copying to WSOLA at maximum ring occupancy.
#include "stretch.hpp"
#include <algorithm>
#include <array>
#include <cstdio>
#include <stdexcept>
#include <vector>

namespace {
using Audio = std::vector<std::int16_t>;
using ps2sound::Stretcher;
constexpr int capacity = 1 << 17;
constexpr int depth = 8192;

void check(bool ok) {
    if (!ok) throw std::runtime_error("ring or playback invariant");
}

Audio run(int prefix, int size, bool fill, bool reset, int &taken) {
    Stretcher s;
    Audio samples(2*(prefix+depth)), out(2*prefix);
    unsigned seed = 43;
    for (auto &v : samples) {
        seed = 1664525u * seed + 1013904223u;
        v = int(seed >> 17) - 16384;
    }
    // At 0.2x the third natural continuation lies outside the search.
    // The strongest match begins 128 frames before the plain read cursor.
    std::copy_n(samples.begin()+2*(prefix-128),1024,samples.begin()+2*(prefix+1024));
    check(s.push(samples.data(),prefix)==unsigned(prefix));
    if (reset) s.flush();
    else {
        check(s.pull(out.data(),prefix,1.)==unsigned(prefix));
        check(std::equal(out.begin(),out.end(),samples.begin()));
    }
    check(s.push(samples.data()+2*prefix,depth)==depth);
    taken = 0;
    if (fill) {
        Audio future(2*capacity,25000);
        taken = int(s.push(future.data(),capacity));
        check(!s.push(future.data(),1));
    }
    out.assign(8192,0);
    for (int n=0; n<4096; n+=size)
        check(s.pull(out.data()+2*n,size,.2)==unsigned(size));
    return out;
}
}

int main() {
    for (bool reset : {false,true}) for (int prefix : {128,640,1024,capacity-256})
    for (int size : {128,256,512,1024,2048}) {
        int taken;
        auto reference = run(prefix,size,false,reset,taken);
        auto full = run(prefix,size,true,reset,taken);
        auto mismatch = std::mismatch(reference.begin(),reference.end(),full.begin()).first;
        std::printf("%d %d %d %d %td\n",int(reset),prefix,size,taken,
                    mismatch==reference.end() ? -1 : (mismatch-reference.begin())/2);
    }
    // Alternate direct pulls, partial hops and full searches while the
    // producer keeps writing all available space. The control has enough
    // history and lookahead but never approaches the physical capacity.
    for (int step : {1,31,128,511,512,513,1024,2048}) {
        Stretcher full, control;
        unsigned seed = 71;
        Audio data(4*capacity), a(2*step), b(2*step);
        for (auto &v : data) {
            seed = 1664525u * seed + 1013904223u;
            v = int(seed >> 17) - 16384;
        }
        auto supply = [&](Stretcher &s, int requested) {
            while (requested > 0) {
                const int start = int(s.head() % (2*capacity));
                const int size = std::min(requested,2*capacity-start);
                const int n = int(s.push(data.data()+2*start,size));
                if (n<size) break;
                requested -= n;
            }
        };
        int first = -1;
        expired_reads = 0;
        for (int i=0; i<384; ++i) {
            supply(full,capacity);
            supply(control,std::max(0,depth-int(control.waiting())));
            const double speed[] = {1.,.2,.2,.4,1.,1.,.95,.5,.5,1.,.2,.1,.4,.7};
            const auto v = speed[(i/3)%14];
            check(control.pull(a.data(),step,v)==unsigned(step));
            check(full.pull(b.data(),step,v)==unsigned(step));
            if (a!=b && first<0) first=i;
        }
        std::printf("alternate %d %d %llu\n",step,first,expired_reads);
    }
}
