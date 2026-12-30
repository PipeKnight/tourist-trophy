// First refill at 49 ms. Vary when the last device request observed
// the stalled producer, independently of the size of the first refill.
#define REFILL_TEST
#include "PalTiming.cpp"

static void check(bool anti, int gap, int phase, int depth, int partial, int resume, int spacing) {
    Test x(anti,depth,gap,phase);
    x.pipe.frame(x.clock(0));
    x.pipe.note_wait(.048);
    const int first = 49*48, second = first+48*resume;
    int step = 0, next = first, last = -1;
    const bool trace = !anti && gap == 21 && resume == 20 && spacing == 960 && phase == 511 &&
                       ((depth == 3712 && partial == 928) || (depth == 4736 && partial == 960));
    double prior = 1;
    for (int t = phase; t <= second+rate; t += (t < second ? spacing : block)) {
        while (next <= t) {
            if (!step) {
                x.push(partial,first);
                if (partial == field) x.pipe.frame(x.clock(first));
                next = second;
            } else {
                x.push(step == 1 && partial < field ? field-partial : field,next);
                x.pipe.frame(x.clock(next));
                x.pipe.note_wait(.010);
                next += field;
            }
            ++step;
        }
        if (t < first) last = t;
        const auto queue = x.pipe.queued_ms()*48;
        x.render(t);
        const double now = x.pipe.tempo();
        if (trace && (t < 8000 || t > second+rate-3000 || (prior == 1) != (now == 1))) {
            std::fprintf(stderr,"depth=%d t=%d q=%.2f tempo=%.6f->%.6f shift=%.2f first_diff=%d\n",
                depth,t,queue,prior,now,x.output-x.pipe.stats().consumed,x.mismatch);
        }
        prior = now;
    }
    x.taps();
    const auto s = x.pipe.stats();
    require(s.slowest >= .2-1e-8 && !s.dropped && last >= 0, "cap, drop or prelude");
    std::printf("%d %d %d %d %d %d %d %d %llu %llu %.9f %d\n",anti,gap,phase,depth,
        partial,resume,spacing,last,(unsigned long long)s.dry,(unsigned long long)s.silence,
        x.pipe.tempo(),x.mismatch);
}

int main() {
    for (bool anti : {false,true}) for (int gap : {21,23})
        for (int phase : {416,511,512,513,640,768,864,895,896,897,927})
            for (int depth : {3712,4096,4736,5120}) for (int partial : {928,960})
                for (int resume : {20,60,150,224}) for (int spacing : {960,1024})
                    check(anti,gap,phase,depth,partial,resume,spacing);
}
