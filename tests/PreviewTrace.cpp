#define REFILL_TEST
#include "PalTiming.cpp"

int main(int argc, char **argv) {
    require(argc==2,"name");
    int index=0;
    for (int n : {0,8,9}) {
        std::puts("start");
        const int phase = n ? 384 : 160;
        Test x(false,n==8 ? 4736 : n==9 ? 4096 : 3744,10,phase,n==9 ? 64 : 32,7.);
        int t = phase;
        const int fields = n==8 ? 42 : 60;
        int next = 0;
        if (n) {
            for (int i=0; i<fields; ++i) {
                const int step = i<fields-n ? block : field;
                if (i) x.push(field,next);
                x.pipe.frame(x.clock(next));
                x.pipe.note_wait((step-480)/double(rate));
                next += step;
                while (t<next) {
                    x.render(t);
                    t += block;
                }
            }
            x.push(128,next);
        } else {
            x.pipe.frame(x.clock(0));
            x.pipe.note_wait(.010);
            next = field+384;
            x.render(t);
            t += 1008;
        }
        const int limit = rate+(n ? next : 384);
        bool partial = n!=0;
        for (; t<limit+16*block; t+=block) {
            while (next<=t) {
                x.push(partial ? field-128 : field,next);
                partial = false;
                x.pipe.frame(x.clock(next));
                x.pipe.note_wait(.010);
                next += field;
            }
            x.render(t);
            if (t<limit && t+block>=limit)
                std::fprintf(stderr,"case %d first mismatch %d\n",n,x.mismatch);
        }
        char path[80];
        std::snprintf(path,sizeof path,"%s-%d.pcm",argv[1],index++);
        auto *file = std::fopen(path,"wb");
        std::vector<std::int16_t> mixed, heard;
        x.pipe.device_tap.take(mixed);
        x.pipe.heard_tap.take(heard);
        const auto stats = x.pipe.stats();
        require(!stats.dropped && stats.pushed==unsigned(x.input) && stats.played==unsigned(x.output) &&
                mixed==heard && mixed.size()==2u*(x.output-x.tap_start),"tap accounting");
        require(file && std::fwrite(mixed.data(),2,mixed.size(),file)==mixed.size() && !std::fclose(file),"trace");
        require(!x.pipe.stats().dry && !x.pipe.stats().silence,"lost audio");
    }
}
