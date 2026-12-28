// Same six fields on different origins of a monotonic seconds clock.
#define REFILL_TEST
#include "PalTiming.cpp"

int main() {
    for (int period : {800,960}) for (int exp=-1; exp<=21; ++exp)
    for (int delta : {-1,0,1,2}) {
        const double start = exp<0 ? 0. : std::ldexp(1.,exp);
        ps2sound::SoundPipe p({true,7.});
        std::array<short,2*field> samples{};
        const int ticks = 6*period+delta;
        for (int i=0; i<=6; ++i) {
            const double now = start + (ticks*i/6)/double(rate);
            p.push(samples.data(),period,now);
            p.frame(now);
            p.note_wait(.010);
            require(i==6 || !p.regular(),"early field");
        }
        std::printf("%d %d %d %d\n",period,exp,delta,int(p.regular()));
        p.push(samples.data(),32,start+(ticks+1)/double(rate));
        require(!p.regular(),"partial write");
        p.reset_cadence();
        require(!p.mark(),"stale marker");
    }
}
