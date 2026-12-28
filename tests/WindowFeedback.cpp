// Feed the same mixer requests to both implementations until the window
// would take different actions. Record actual callbacks after each action.
#include "baseline.hpp"
#include "stretch.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <stdexcept>
#include "decisions.hpp"

namespace {
void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}
using Block = std::array<std::int16_t,2048>;
#ifdef PRESERVE_PACING
constexpr bool separate=true;
double clock_depth(const ps2sound::SoundPipe& pipe) { return pipe.pacing_ms(); }
#else
constexpr bool separate=false;
double clock_depth(const ps2sound::SoundPipe& pipe) { return pipe.queued_ms(); }
#endif
struct Test {
    baseline::SoundPipe a;
    ps2sound::SoundPipe b;
    unsigned seed=79;
    int ticks=0;
    double now() const { return 2.+ticks/48000.; }
    void push(int count) {
        std::array<std::int16_t,64> data;
        for (int j=0;j<count;j+=32) {
            for (auto &x:data) {
                seed=seed*1664525u+1013904223u;
                x=int(seed>>17)-16384;
            }
            a.push(data.data(),32,now());
            b.push(data.data(),32,now());
        }
        a.frame(now());
        b.frame(now());
        require(!a.stats().dropped && !b.stats().dropped && a.full()==b.full(),"admission");
    }
    void render() {
        Block x,y;
        a.render(x.data(),1024,now());
        b.render(y.data(),1024,now());
        require(x==y && a.tempo()==b.tempo() && a.full()==b.full(),"playback");
        ticks+=1024;
    }
    void exhaust() {
        push(3712);
        ticks+=800;
        push(800);
        render();
        bool delayed=false;
        for (int i=0;i<48;++i) {
            const double q=a.queued_ms()*48.;
            if (!delayed && q>=384 && q<512) {
                ticks+=224*48;
                delayed=true;
            }
            render();
            if (a.queued_ms()==0.) break;
        }
        require(delayed && a.stats().consumed==4512 && b.stats().consumed==4512,"control");
    }
};

void compare_clock(int batch,int rate) {
    Test t;
    t.exhaust();
    int periods=0, maximum=0, holds=0;
    for (int i=1;i<=16;++i) {
        t.push(batch);
        const auto old=t.a.queued_ms(), revised=clock_depth(t.b);
        require(std::abs(t.b.queued_ms()*48.-batch*i)<1e-7,"refill");
        if (separate) require(old==revised,"period input");
        const int difference=period(revised,rate)-period(old,rate);
        if (difference) ++periods;
        maximum=std::max(maximum,std::abs(difference));
        holds+=(old>135.)!=(revised>135.);
        holds+=(old>270.)!=(revised>270.);
        t.ticks+=batch;
    }
    std::printf("%d Hz: %d changed periods, max %d ticks at 10 MHz, %d changed holds\n",
                rate,periods,maximum,holds);
    require(holds==0 && (separate ? periods==0 && maximum==0 : periods>0 && maximum>0),"clock decisions");
    // Both endpoints are stopped on rewind. Check the real 80 ms release
    // threshold with two device requests within the 120 ms prime interval.
    t.a.rewind(t.now());
    t.b.rewind(t.now());
    t.push(3808);
    t.render();
    require(t.a.stats().priming==1024 && t.b.stats().priming==1024,"early release");
    const auto played=t.a.stats().played;
    t.push(32);
    t.render();
    require(t.a.stats().priming==1024 && t.b.stats().priming==1024 &&
            t.b.stats().played==played+1024,"late release");
}

void boundary(int count) {
    Test t;
    t.exhaust();
    t.push(count);
    const double old=t.a.queued_ms(), revised=clock_depth(t.b);
    require(std::abs(t.b.queued_ms()*48.-count)<1e-7,"boundary refill");
    const bool x=fade(old), y=fade(revised);
    std::printf("refill %d: control %.6f revised %.6f frames; shutdown %d/%d; hold %d/%d\n",
        count,48.*old,48.*revised,x,y,old>135.,revised>135.);
    require((x!=y)==(!separate && count==1280),"fade threshold");
    require(((old>135.)!=(revised>135.))==(!separate && count==6496),"Linux ceiling");
    if (count>1312) return;
    t.a.hold_menu_audio(x);
    t.b.hold_menu_audio(y);
    const auto first=t.a.stats().silence, second=t.b.stats().silence;
    int different=0;
    for (int i=0;i<4;++i) {
        Block left,right;
        t.a.render(left.data(),1024,t.now());
        t.b.render(right.data(),1024,t.now());
        different+=left!=right;
        t.ticks+=1024;
    }
    std::printf("shutdown: %d different blocks, control %llu revised %llu silence frames\n",
        different,(unsigned long long)(t.a.stats().silence-first),
        (unsigned long long)(t.b.stats().silence-second));
    require(!different && t.a.stats().silence-first==(x ? 0u : 4096u) &&
            t.b.stats().silence-second==(y ? 0u : 4096u),"shutdown callback accounting");
}
}

int main() {
    std::setvbuf(stdout,nullptr,_IONBF,0);
    for (int count:{1248,1280,1312,6464,6496,6528}) boundary(count);
    compare_clock(800,60);
    compare_clock(960,50);
}
