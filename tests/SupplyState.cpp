// Verify the six-field supply measurement and the lifetime of tentative audio.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
void boundary(int period, int ticks, double origin) {
    ps2sound::SoundPipe p({true,7.});
    std::array<short,2*field> data{};
    for (int i=0; i<=6; ++i) {
        const int time = ticks*i/6;
        const double now = origin + time/double(rate);
        p.push(data.data(),period,now);
        p.frame(now);
        p.note_wait(.010);
#ifdef PARTIAL_RESERVE
        const bool fast = i==6 && ticks <= 6*period+1;
        if (p.regular()!=fast)
            std::printf("threshold mismatch: origin %.0f field %d ticks %d period %d expected %d\n",
                        origin,i,ticks,period,int(fast));
#else
        const bool fast = i==6 && 6*period*100 >= ticks*98;
#endif
        require(p.regular() == fast,"six-field supply threshold");
    }
    p.push(data.data(),32,origin+(ticks+1)/double(rate));
    require(!p.regular(),"partial push reused the last field");
    p.reset_cadence();
    require(!p.mark(),"uncleared cadence marker");
}

void clear(bool rewind, int phase, int requests, bool anti) {
    Test x(anti,3712,10,phase,64,7);
    auto& p = x.pipe;
    p.frame(x.clock(0));
    for (int i=0; i<requests; ++i) x.render(phase+i*block);
    const auto& r = p.reader();
#ifdef PARTIAL_RESERVE
    require(r.requested_head==p.stats().pushed,"wrong requested head");
#endif
    if (requests==2)
        require(r.quiet_head && r.quiet_last>=0 && r.preview && r.copied==x.output,
                "expected provisional audio");
    else
        require(r.delayed_head && r.stretching(),"expected delayed input");
    require(!p.stats().dry,"unexpected starvation before reset");
    if (rewind) {
        p.rewind(x.clock(4*block));
    } else {
        p.flush();
        x.render(4*block);
        p.reset_cadence();
    }
    require(!p.mark() && !r.quiet_head && r.quiet_last<0 && !r.delayed_head &&
            !r.preview && r.copied==-1 && !r.stretching() && p.queued_ms()==0,
            "stale reserve after reset");
#ifdef PARTIAL_RESERVE
    require(!r.requested_head,"previous request survived reset");
#endif
    const auto stats = p.stats();
    std::array<short,2*block> data{},out{};
    data.fill(-3412);
    for (int i=0; i<4; ++i) {
        const double now = x.clock((5+i)*block);
        p.push(data.data(),block,now);
        p.frame(now);
        require(!p.regular(),"accepted an incomplete history");
    }
    p.render(out.data(),block,x.clock(9*block));
    require(std::all_of(out.begin()+192,out.end(),[](short n){return n==-3412;}) &&
            p.stats().dry==stats.dry && p.stats().played==stats.played+block,
            "old audio after reset");
}
}

int main() {
    std::setbuf(stdout,nullptr);
    for (int period : {800,960}) for (double origin : {0.,2.,870891.})
        for (int delta : {-1,0,1,2}) boundary(period,6*period*100/98+delta,origin);
    std::puts("24 supply thresholds, partial writes and cadence resets passed");
    for (bool rewind : {false,true}) for (int phase : {1,16,24})
        for (int requests : {2,3}) for (bool inverse : {false,true})
            clear(rewind,phase,requests,inverse);
    std::puts("24 flush and rewind checks passed, including first post-reset audio");
#ifdef PARTIAL_RESERVE
    for (int period : {800,960}) for (double origin : {0.,2.,870891.})
        for (int delta : {-1,0,1,2}) boundary(period,6*period+delta,origin);
    std::puts("24 additional one-tick supply checks passed");
#endif
}
