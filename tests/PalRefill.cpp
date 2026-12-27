// Resume with a partial refresh, then stall again. Compare to the same
// pattern on the unchanged mixer, including the first second after refill.
#define REFILL_TEST
#include "PalTiming.cpp"

static void check(bool anti, int gap, int depth, int partial, int resume, int spacing) {
    Test x(anti, depth, gap, 48);
    x.pipe.frame(x.clock(0));
    x.pipe.note_wait(.048);
    const int first = 49*48, second = first + resume*48;
    int step = 0, next = first;
    for (int t = 48; t <= second + rate; t += (t < second ? spacing : block)) {
        while (next <= t) {
            if (!step) {
                x.push(partial, first);
                if (partial == field) x.pipe.frame(x.clock(first));
                next = second;
            } else {
                const int amount = step == 1 && partial < field ? field-partial : field;
                x.push(amount, next);
                x.pipe.frame(x.clock(next));
                x.pipe.note_wait(.010);
                next += field;
            }
            ++step;
        }
        x.render(t);
    }
    x.taps();
    const auto s = x.pipe.stats();
    require(s.slowest >= .2 - 1e-8 && s.dropped == 0, "stretch cap or queue overflow");
    std::printf("%d %d %d %d %d %d %llu %llu %.3f %.3f\n",
                anti, gap, depth, partial, resume, spacing, (unsigned long long)s.dry,
                (unsigned long long)s.silence, x.pipe.tempo(), x.pipe.queued_ms());
}

int main() {
    for (bool anti : {false,true})
        for (int gap : {10,21,23})
            for (int depth : {3712,4096,4736,5120})
                for (int partial : {32,128,480,928,960})
                    for (int resume : {20,60,100,150,224})
                        for (int spacing : {864,960,1024})
                            check(anti, gap, depth, partial, resume, spacing);
}
