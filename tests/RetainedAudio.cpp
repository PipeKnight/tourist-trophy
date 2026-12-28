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

constexpr int sizes[] = {1,31,32,127,255,511,512,513,960,1023,1024,1025,2048};

// Keep the two heads at different depths but feed the same stream relative
// to each reset, even after a flush in the middle of a synthesized hop.
void variable(unsigned seed, bool align) {
    Stretcher full, control;
    Audio data(4*capacity), a(4096), b(4096);
    auto next = [&] { return seed = 1664525u*seed + 1013904223u; };
    for (auto &v : data) v = int(next() >> 17) - 16384;
    constexpr double speeds[] = {1.,.05,1.,.2,.95,.1,.4,1.,.7,.999,1.};
    int first = -1, paused = 0, resets = 0;
    expired_reads = 0;
    for (unsigned epoch=0; epoch<8; ++epoch) {
        const auto start = full.head(), other = control.head();
        if (align) check(start==other);
        auto supply = [&](Stretcher &s, std::uint64_t base, int count) {
            while (count>0) {
                const int i = int((s.head()-base+epoch*32771)%(2*capacity));
                const int size = std::min(count,2*capacity-i);
                const int n = int(s.push(data.data()+2*i,size));
                if (n<size) break;
                count -= n;
            }
        };
        for (int i=0; i<384; ++i) {
            // Even three consecutive maximum requests leave enough lookahead
            // on the shallow side. Compare identical search ranges.
            if (i%37<35) {
                supply(full,start,capacity);
                supply(control,other,std::max(0,2*depth-int(control.waiting())));
            } else ++paused;
            const int size = i==383 ? 31 : sizes[next()%std::size(sizes)];
            const double speed = i==383 ? .2 : speeds[next()%std::size(speeds)];
            check(control.pull(a.data(),size,speed)==unsigned(size));
            check(full.pull(b.data(),size,speed)==unsigned(size));
            if (first < 0 && !std::equal(a.begin(),a.begin()+2*size,b.begin())) first=int(epoch)*384+i;
        }
        full.flush();
        control.flush();
        // The nominal cursor is a double. Keep identical absolute frame
        // numbers in the two searches to isolate ring occupancy from rounding.
        if (align) {
            check(control.head()<=full.head());
            while (control.head()<full.head()) {
                const auto n=std::min<std::uint64_t>(capacity,full.head()-control.head());
                check(control.push(data.data(),n)==n);
                control.flush();
            }
        }
        check(full.waiting()==0 && control.waiting()==0);
        ++resets;
    }
    std::printf("%s %d %d %d %llu\n",align?"aligned":"variable",paused,resets,first,expired_reads);
}

// Keep the host's 500 ms guard in place. Stop the consumer long enough to
// force rejected writes, then stop the producer and let the device drain.
void guarded(int batch) {
    ps2sound::SoundPipe p;
    Audio input(64), output(4096);
    std::uint64_t ticks=0, offered=0, peak=0;
    auto now = [&]{ return 1. + ticks/48000.; };
    unsigned seed=59;
    expired_reads=0;
    unsigned high=0, negative=0;
    std::uint64_t output_hash=14695981039346656037ull;
    for (int i=0; i<4096; ++i) {
        if (i%512==48) p.rewind(now());
        if (i%512==304) p.flush();
        if (i%256<144) {
            for (int k=0; k<batch; k+=32) {
                for (auto &v : input) {
                    seed=1664525u*seed+1013904223u;
                    v=int(seed>>17)-16384;
                }
                const double before=p.queued_ms()*48.;
                const auto old=p.stats().pushed;
                p.push(input.data(),32,now());
                offered+=32;
                const auto queued = p.queued_ms()*48.;
                // The consumer may have switched from nominal to contiguous
                // playback since the last push. Test writes at their own boundary.
                const auto accepted=p.stats().pushed-old;
                if (before>24032.001) ++high;
                if (before<0) ++negative;
                if (!(before>=-129. && (accepted==32 ? before<=24000.001 && queued<=24032.001 :
                                    accepted==0 && before>=23999.999 && queued==before))) {
                    std::fprintf(stderr,"guarded %d request %d push %d queue %.9f -> %.9f speed %.9f\n",
                                 batch,i,k,before,queued,p.tempo());
                    check(false);
                }
                if (queued>0.) peak=std::max(peak,std::uint64_t(queued+.5));
            }
            p.frame(now());
        }
        const int request=sizes[(i*7)%std::size(sizes)];
        if (i%256>=40) {
            const double before=p.queued_ms()*48., tempo=p.tempo();
            const bool searching=p.searching();
            p.render(output.data(),request,now());
            for (int j=0; j<2*request; ++j)
                output_hash=(output_hash^std::uint16_t(output[j]))*1099511628211ull;
            const double after=p.queued_ms()*48.;
            const auto stats=p.stats();
            if (after>=0) check(stats.consumed+stats.discarded<=stats.pushed+.00001);
            else check(stats.consumed+stats.discarded>stats.pushed);
            if (after<0) {
                if (!negative) std::fprintf(stderr,"first negative %d i=%d size=%d tempo %.9f -> %.9f queue %.9f -> %.9f\n",
                                            batch,i,request,tempo,p.tempo(),before,after);
                ++negative;
                check(after>=-129.);
            }
            if (after>before+.001) {
                std::fprintf(stderr,"render %d i=%d size=%d tempo %.9f -> %.9f queue %.9f -> %.9f\n",
                             batch,i,request,tempo,p.tempo(),before,after);
                check(searching && !p.searching() && p.tempo()==1. && after-before<=640.001);
            }
        }
        ticks+=request;
    }
    const auto stats=p.stats();
    std::printf("guarded %d %llu %llu %llu %llu %llu %llu %016llx %u %llu\n",batch,
        (unsigned long long)peak,(unsigned long long)stats.pushed,(unsigned long long)stats.dropped,
        (unsigned long long)stats.played,(unsigned long long)stats.dry,(unsigned long long)stats.stretched,
        (unsigned long long)output_hash,negative,expired_reads);
    std::fprintf(stderr,"guarded %d offered %llu accepted %llu dropped %llu discarded %.9f peak %llu high %u\n",
        batch,(unsigned long long)offered,(unsigned long long)stats.pushed,(unsigned long long)stats.dropped,
        stats.discarded,(unsigned long long)peak,high);
    check(stats.pushed+stats.dropped==offered && stats.pushed>8*capacity);
    check(peak>24000 && stats.dropped && stats.dry && stats.stretched && stats.discarded>0);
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
    std::setvbuf(stdout,nullptr,_IONBF,0);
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
    for (bool align : {false,true})
        for (unsigned seed : {3,59,101,179}) variable(seed,align);
    for (int n : {800,960}) guarded(n);
}
