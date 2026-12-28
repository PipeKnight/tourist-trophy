// Stop the producer on either side of publishing a 32-frame write.
// Queue depth and the age of the latest samples must agree.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
Test *interrupted = nullptr;
int request_tick;
double at_request;
void read_block(Test& x, int tick) {
    at_request = x.pipe.queued_ms()*48;
    x.render(tick);
}
}

void before_publish() {
    if (!interrupted) return;
    Test* x = interrupted;
    interrupted = nullptr;
    read_block(*x, request_tick);
}

int main() {
    for (bool inverse : {false,true}) for (int warmup : {32,64})
    for (int gap : {10,21,23}) for (int depth : {3712,4096,4736})
    for (int phase : {1,192,512}) for (int fields : {0,6,12})
    for (int pause : {0,100,150,224}) for (int point : {0,1,2}) {
        Test x(inverse,depth,gap,phase,warmup,TEST_LIMIT);
        for (int i=0; i<=fields; ++i) {
            const int t = i*field;
            if (i) x.push(field,t);
            x.pipe.frame(x.clock(t));
            x.pipe.note_wait(.010);
            x.render(i*block+phase);
        }
        require(!x.pipe.stats().dry,"dry before interrupt");
        const int time = (fields+1)*block+phase;
        const double initial = x.pipe.queued_ms()*48;
        if (point==0) read_block(x,time);
        if (point==1) {
            interrupted = &x;
            request_tick = time;
        }
        x.push(32,time);
        if (point==2) read_block(x,time);
        const int added = point==2 || (point==1 && AFTER_HEAD) ? 32 : 0;
        require(!interrupted && std::abs(at_request-initial-added)<1e-6,
                "callback at wrong side of publication");
        const double tempo = x.pipe.tempo(), position = x.pipe.stats().consumed;
        const int resume = time+pause*48;
        int next = resume;
        for (int t=time+block; t<resume+rate; t+=block) {
            while (next<=t) {
                x.push(next==resume ? field-32 : field,next);
                x.pipe.frame(x.clock(next));
                x.pipe.note_wait(.010);
                next += field;
            }
            x.render(t);
        }
        x.taps();
        const auto s = x.pipe.stats();
        require(!s.dropped && s.slowest>=1./TEST_LIMIT-1e-8,"overflow or cap");
        std::printf("%d %d %d %d %d %d %d %d %.6f %.9f %.6f %llu %llu %d %.9f\n",
                    inverse,warmup,gap,depth,phase,fields,pause,point,at_request,tempo,position,
                    (unsigned long long)s.dry,(unsigned long long)s.silence,x.mismatch,x.pipe.tempo());
    }
}
