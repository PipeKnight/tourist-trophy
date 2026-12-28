// Check the public counters after every write, render and reset. The control
// is the exact step-bounded mixer; both pipes receive the same input.
#include "baseline.hpp"
#include "stretch.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <stdexcept>
#include <vector>

namespace {
void check(bool ok, const char *why) {
    if (!ok) throw std::runtime_error(why);
}
using Sample = std::int16_t;
constexpr int sizes[] = {1,31,32,127,255,511,512,513,960,1023,1024,1025,2048};
int backwards=0, refills=0, transitions=0, silent=0, changes=0;

struct Test {
    baseline::SoundPipe a;
    ps2sound::SoundPipe b;
    std::array<Sample,4096> x{}, y{};
    unsigned seed=59;
    int ticks=0;
    double charge=0, discarded=0, consumed=0;
    double now() const { return 1.+ticks/48000.; }
    Test() {
        a.device_tap.on=b.device_tap.on=a.heard_tap.on=b.heard_tap.on=true;
    }
    void compare() {
        const auto old=a.stats();
        const auto s=b.stats();
        check(a.tempo()==b.tempo() && a.full()==b.full(),"feedback");
        check(old.pushed==s.pushed && old.dropped==s.dropped && old.dry==s.dry &&
              old.played==s.played && old.silence==s.silence && old.priming==s.priming &&
              old.stretched==s.stretched && old.at_cap==s.at_cap && old.slowest==s.slowest,"stats");
        check(s.consumed>=consumed && s.discarded+1e-8>=discarded,"went backwards");
        check(std::abs(s.consumed+s.discarded-charge)<1e-7,"charge");
        check(b.queued_ms()>=0 && std::abs(s.pushed-charge-48.*b.queued_ms())<1e-7,"queue");
        if (std::abs(a.queued_ms()-b.queued_ms())>1e-7) ++changes;
        consumed=s.consumed;
        discarded=s.discarded;
    }
    void push(int n) {
        std::array<Sample,64> data;
        for (int j=0;j<n;j+=32) {
            for (auto &v:data) {
                seed=seed*1664525u+1013904223u;
                v=int(seed>>17)-16384;
            }
            const auto prior=b.stats().pushed;
            const double before=b.queued_ms()*48.;
            a.push(data.data(),32,now());
            b.push(data.data(),32,now());
            const auto accepted=b.stats().pushed-prior;
            check(std::abs(b.queued_ms()*48.-before-accepted)<1e-7,"refill");
            compare();
        }
        a.frame(now());
        b.frame(now());
        compare();
    }
    void render(int n, bool flush=false) {
        const auto prior=a.stats();
        const bool stretching=a.searching();
        if (flush) {
            a.flush(); b.flush();
            charge=prior.pushed;
        }
        a.render(x.data(),n,now());
        b.render(y.data(),n,now());
        check(std::equal(x.begin(),x.begin()+n*2,y.begin()),"device output");
        const auto next=a.stats();
        if (next.played>prior.played) charge=std::max(charge,a.charge());
        else ++silent;
        if (stretching && !a.searching() && !flush) ++transitions;
        if (next.consumed+1e-7<prior.consumed) {
            if (!backwards) std::printf("control size %d consumed %.9f -> %.9f\n",
                                       n,prior.consumed,next.consumed);
            ++backwards;
        }
        compare();
        ticks+=n;
    }
    void rewind() {
        charge=a.stats().pushed;
        a.rewind(now()); b.rewind(now());
        compare();
    }
    void taps() {
        std::vector<Sample> l,r;
        a.device_tap.take(l); b.device_tap.take(r);
        check(!l.empty() && l==r,"mixed tap");
        l.clear(); r.clear();
        a.heard_tap.take(l); b.heard_tap.take(r);
        check(!l.empty() && l==r,"heard tap");
    }
};

void refill() {
    Test t;
    t.seed=79;
    t.ticks=48000;
    t.push(3712);
    t.ticks+=800;
    t.push(800);
    t.render(1024);
    bool delayed=false;
    for (int i=0;i<48;++i) {
        const double q=t.a.queued_ms()*48.;
        if (!delayed && q>=384. && q<512.) {
            delayed=true;
            t.ticks+=224*48;
        }
        t.render(1024);
        if (t.a.queued_ms()==0.) break;
    }
    check(delayed && t.consumed==4512,"depth control");
    for (int count=32;count<=128;count+=32) {
        t.push(32);
        t.render(1024);
        const double prior=t.a.queued_ms()*48.;
        std::printf("after %d writes: control %.9f revised %.9f\n",count/32,prior,t.b.queued_ms()*48.);
        if (prior<count-.01) ++refills;
        check(t.consumed==4512 && std::abs(t.b.queued_ms()*48.-count)<1e-7,"silent refill");
    }
    t.rewind();
    check(t.discarded==128,"discard after late writes");
    t.taps();
}
}

int main() {
    std::setvbuf(stdout,nullptr,_IONBF,0);
    refill();
    for (int batch:{800,960}) for (int fixed:{0,1024}) {
        Test t;
        const int start=backwards, mismatches=changes;
        for (int i=0;i<4096;++i) {
            if (i%512==48) t.rewind();
            if (i%256<144) t.push(batch);
            const int request=fixed ? fixed : sizes[(i*7)%std::size(sizes)];
            if (i%256>=40) t.render(request,i%512==304);
            else t.ticks+=request;
        }
        t.taps();
        const auto s=t.b.stats();
        std::printf("batch %d fixed %d backwards %d differing depths %d; accepted %llu dropped %llu played %llu\n",
                    batch,fixed,backwards-start,changes-mismatches,(unsigned long long)s.pushed,
                    (unsigned long long)s.dropped,(unsigned long long)s.played);
    }
    std::printf("transitions %d silent %d backwards %d short refills %d\n",transitions,silent,backwards,refills);
    check(transitions && silent && backwards && refills==4,"missing controls");
}
