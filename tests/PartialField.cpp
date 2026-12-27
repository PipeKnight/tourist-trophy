// Stop after the first SPU2 batch of a field. The producer's six-field
// estimate can still report full speed throughout the interruption.
#define REFILL_TEST
#include "PalTiming.cpp"

int main() {
    for (bool inverse : {false,true}) for (int warmup : {32,64})
    for (int fields : {5,6,7}) for (int gap : {10,21,23})
    for (int target : {2144,2176,2208,2656,2688,2720,3040,3072,3104})
#ifdef COMPLETED_FIELD
    for (int age : {863,864,865,1055,1056,1057,1535,1536,1537,1919,1920,1921,2399,2400,2401})
    for (int pause : {0,100,150,224}) {
        const int phase = 1, batch = 0, first = fields*field+age, key = age;
#else
    for (int phase : {1,96,384}) for (int pause : {0,20,60,100,150,224}) {
        const int batch = 32, first = (fields+1)*block+phase, key = phase;
#endif
        const int depth = target+block+fields*(block-field)-batch;
        Test x(inverse,depth,gap,phase,warmup,TEST_LIMIT);
        x.pipe.frame(x.clock(0));
        x.pipe.note_wait(.010);
        x.render(phase);
        for (int i=1; i<=fields; ++i) {
            const int t = i*field;
            x.push(field,t);
            x.pipe.frame(x.clock(t));
            x.pipe.note_wait(.010);
            x.render(i*block+phase);
        }
        const int start = (fields+1)*field, resume = start+48*pause;
        if (batch) x.push(batch,start);
        require(fields*block+phase < std::min(first,start) && !x.pipe.stats().dry, "prelude clock or dry");
        const double before = x.pipe.queued_ms()*48;
        const int early = x.mismatch;
        int next = resume;
        double tempo = -1;
        for (int t = first; t < resume+rate; t += block) {
            while (next <= t) {
                x.push(next == resume ? field-batch : field,next);
                x.pipe.frame(x.clock(next));
                x.pipe.note_wait(.010);
                next += field;
            }
            x.render(t);
            if (tempo < 0) tempo = x.pipe.tempo();
        }
        x.taps();
        const auto s = x.pipe.stats();
        require(!s.dropped && s.slowest >= 1./TEST_LIMIT-1e-8, "overflow or cap");
        std::printf("%d %d %d %d %d %d %d %d %.6f %.9f %llu %llu %d %.9f\n",
                    inverse,warmup,fields,gap,target,key,pause,early,before,tempo,
                    (unsigned long long)s.dry,(unsigned long long)s.silence,x.mismatch,x.pipe.tempo());
    }
}
