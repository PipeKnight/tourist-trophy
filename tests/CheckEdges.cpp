// Same push clock as the short jitter comparison. Sample the old end point
// before continuing the clock, so a transient change remains a test failure.
#define REFILL_TEST
// Use the staged fixture in the test include directory, with 5x/7x selection.
#include <PalTiming.cpp>

int main() {
    for (int priming : {32,64}) for (bool inverse : {false,true})
    for (int gap : {10,21,23})
    for (int depth : {3680,3712,3744,3840,3872,3904,4064,4096,4128})
    for (int age : {864,1056,1200,1536}) for (int shift : {-1,0,1})
    for (int delay : {0,128,384,512,960,1440}) {
        // The second request sees age +/- one tick unless the first field
        // is already available. Include both sides of that refill.
        const int phase = std::max(1,age-1024);
        Test x(inverse,depth,gap,phase,priming);
        x.pipe.frame(x.clock(0));
        x.pipe.note_wait(.010);
        int next = field+delay, t = age+shift;
        x.render(phase);
        auto request = [&] {
            while (next <= t) {
                x.push(field,next);
                x.pipe.frame(x.clock(next));
                x.pipe.note_wait(.010);
                next += field;
            }
            x.render(t);
            t += block;
        };
        while (t < rate+delay) request();
        const int first = x.mismatch;
        const double end = x.pipe.tempo(), queue = x.pipe.queued_ms();
        for (int i=0; i<8; ++i) request();
        x.taps();
        const auto s = x.pipe.stats();
        require(!s.dropped && !s.dry && !s.silence && s.slowest >= 1./playback_limit-1e-8, "loss or cap");
        std::printf("%d %d %d %d %d %d %d %d %.9f %.6f %d %.9f %.6f\n",
                    priming,inverse,gap,depth,age,shift,delay,first,end,queue,
                    x.mismatch,x.pipe.tempo(),x.pipe.queued_ms());
    }
}
