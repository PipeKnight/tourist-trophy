// Pause before or during a field, or just after publishing it. The producer
// can still report full speed throughout the interruption.
#define REFILL_TEST
#include "PalTiming.cpp"

int main() {
#ifdef PACED_FIELD
    static_assert(PACED_RECENT < 40);
#endif
    for (bool inverse : {false,true}) for (int warmup : {32,64})
#ifdef PACED_FIELD
    // Keep the device clock fixed. Vary the rate of complete PAL fields
    // either side of 98%, or resume normal speed near the sixth field.
#if PACED_RECENT > 24
    // Leave room for a slow prelude even with a full wall-time history.
    for (int fields : {40,42,60}) for (int gap : {10,21,23})
#else
    for (int fields : {24,42,60}) for (int gap : {10,21,23})
#endif
    for (int depth : {3712,4096,4736})
    for (int phase : {1,384,959}) for (int batch : {128,480,928,960})
    for (int pause : {0,100,150,224}) {
        const auto stamp = [](int i, int total) {
            const int slow = std::min(i, total - PACED_RECENT);
            return slow*PACED_FIELD + (i-slow)*field;
        };
        const int start = stamp(fields,fields), target = depth, key = phase;
        const int resume = start+48*pause+(batch==field ? field : 0);
        Test x(inverse,depth,gap,phase,warmup,TEST_LIMIT);
        int first = phase;
        for (int i=0; i<fields; ++i) {
            const int t = stamp(i,fields);
            if (i) x.push(field,t);
            x.pipe.frame(x.clock(t));
            x.pipe.note_wait((stamp(i+1,fields)-t-480)/double(rate));
            while (first<stamp(i+1,fields)) {
                x.render(first);
                first += block;
            }
        }
        require(first>=start && first<start+block && !x.pipe.stats().dry,"paced prelude");
        x.push(batch,start);
        if (batch==field) {
            x.pipe.frame(x.clock(start));
            x.pipe.note_wait(.010);
        }
#elif defined(ARRIVING_FIELD)
    // A PAL field every device period consumes 64 frames of headroom per
    // request. The device sees new data, but the queue is shrinking.
    for (int fields : {12,20,24}) for (int gap : {10,21,23})
    for (int depth : {3712,3840,4096,4736})
    for (int phase : {1,384,959}) for (int batch : {128,480,928,960})
    for (int pause : {0,100,150,224}) {
        const int start = fields*block, first = start+phase, key = phase;
        const int resume = start+48*pause+(batch==field ? field : 0);
        const int target = depth;
        Test x(inverse,depth,gap,phase,warmup,TEST_LIMIT);
        for (int i=0; i<fields; ++i) {
            const int t = i*block;
            if (i) x.push(field,t);
            x.pipe.frame(x.clock(t));
            x.pipe.note_wait((block-480)/double(rate));
            x.render(t+phase);
        }
        x.push(batch,start);
        if (batch==field) {
            x.pipe.frame(x.clock(start));
            x.pipe.note_wait(.010);
        }
        require(!x.pipe.stats().dry,"prelude dry");
#else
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
#endif
        const double before = x.pipe.queued_ms()*48;
        const int early = x.mismatch;
        int next = resume;
        double tempo = -1;
        for (int t = first; t < resume+rate; t += block) {
            while (next <= t) {
                x.push(next == resume && batch < field ? field-batch : field,next);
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
        std::printf("%d %d %d %d %d %d %d %d %d %.6f %.9f %llu %llu %d %.9f\n",
                    inverse,warmup,fields,gap,target,key,batch,pause,early,before,tempo,
                    (unsigned long long)s.dry,(unsigned long long)s.silence,x.mismatch,x.pipe.tempo());
    }
}
