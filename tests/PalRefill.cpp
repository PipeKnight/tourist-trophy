// A producer catches up for two refreshes. Delay part of the third and
// compare the position of the next underrun on the same virtual clock.
#define REFILL_TEST
#include "PalTiming.cpp"

static void check(bool anti, int gap, int phase, int partial, int resume, int spacing) {
    Test x(anti, 4736, gap, phase);
    x.pipe.frame(x.clock(0));
    x.pipe.note_wait(2311. / rate);
    for (int t = phase; t < 2348; t += block) x.render(t);
    x.push(field, 2348);
    x.pipe.frame(x.clock(2348));
    x.push(field, 2764);
    x.pipe.frame(x.clock(2764));
    // All three initial requests precede the first refill. The fourth
    // may see only part of the third catch-up field.
    const int first = phase + 3*block, second = first + resume*48;
    x.push(partial, first-1);
    if (partial == field) x.pipe.frame(x.clock(first-1));
    int next = second;
    for (int t = first; t <= second + rate; t += (t < second ? spacing : block)) {
        while (next <= t) {
            x.push(next == second && partial < field ? field-partial : field, next);
            x.pipe.frame(x.clock(next));
            x.pipe.note_wait(.010);
            next += field;
        }
        const auto queued = 48*x.pipe.queued_ms();
        const auto prior = x.pipe.tempo();
        x.render(t);
        if (anti && gap == 10 && phase == 192 && partial == 32 && resume == 12 && spacing == 864 &&
            t <= 16416) {
            std::fprintf(stderr,"retry tick %d q %.3f tempo %.6f -> %.6f first_diff %d\n",
                         t, queued, prior, x.pipe.tempo(), x.mismatch);
        }
    }
    x.taps();
    const auto s = x.pipe.stats();
    require(s.slowest >= .2 - 1e-8 && s.dropped == 0, "stretch cap or queue overflow");
    std::printf("%d %d %d %d %d %d %llu %llu %.6f %.3f %d\n",
                anti, gap, phase, partial, resume, spacing, (unsigned long long)s.dry,
                (unsigned long long)s.silence, x.pipe.tempo(), x.pipe.queued_ms(), x.mismatch);
}

int main() {
    for (bool anti : {false,true})
        for (int gap : {10,21,23})
            for (int phase : {96,192,288})
                for (int partial : {32,256,384,416,480,576,928,960})
                    for (int resume : {12,60,100,150,224})
                        for (int spacing : {864,960,1024})
                            check(anti, gap, phase, partial, resume, spacing);
}
