// A 60 ms late refill leaves an old 40 ms reserve. What happens when
// a second interruption starts just as playback returns to normal?
#define REFILL_TEST
#include "PalTiming.cpp"

static void check(bool anti, int depth, int phase, int fields, int pause, int partial) {
    Test x(anti,depth,10,phase,64,TEST_LIMIT);
    x.pipe.frame(x.clock(0));
    int next = phase;
    auto until = [&](int t) {
        while (next < t) {
            x.render(next);
            next += block;
        }
    };
    const int first = 60*48;
    for (int i = 0; i < fields; ++i) {
        int t = first+i*field;
        until(t);
        x.push(field,t);
        x.pipe.frame(x.clock(t));
        if (i+1 < fields) x.pipe.note_wait(.010);
    }
    const int start = first+fields*field;
    until(start);
    const auto before = x.pipe.stats();
    const double queue = x.pipe.queued_ms(), tempo = x.pipe.tempo();
    if (partial) x.push(partial,start);
    const int resume = start+pause*48;
    until(resume);
    const auto stopped = x.pipe.stats();
    for (int i = 0; i < 50; ++i) {
        int t = resume+i*field;
        until(t);
        x.push(i ? field : field-partial,t);
        x.pipe.frame(x.clock(t));
        x.pipe.note_wait(.010);
    }
    until(resume+rate);
    x.taps();
    const auto s = x.pipe.stats();
    require(!before.dry && !before.silence && !s.dropped && s.slowest >= 1./TEST_LIMIT-1e-8,
            "unexpected loss before the second interruption, overflow or tempo");
    std::printf("%d %d %d %d %d %d %llu %llu %llu %.6f %.6f %.6f %.6f\n",
                anti,depth,phase,fields,pause,partial,(unsigned long long)s.dry,
                (unsigned long long)s.silence,(unsigned long long)stopped.silence,
                queue,tempo,x.pipe.queued_ms(),x.pipe.tempo());
}

int main() {
    for (bool anti : {false,true}) for (int depth : {3712,4096,4736})
        for (int phase : {1,96,192,512,768,1023}) for (int fields : {1,3,6,12,24,48})
            for (int pause : {0,100,150,225}) for (int partial : {0,32,480,928})
                check(anti,depth,phase,fields,pause,partial);
}
