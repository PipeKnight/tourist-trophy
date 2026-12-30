// Compare the first seconds of sustained slow production after one
// or two pauses. All data are synthetic. Units are 48 kHz sample ticks.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
void run(int hz, int speed, int phase, int depth, int pause, bool paired, bool anti) {
    const int size = rate/hz;
    const int interval = int(std::lround(double(rate)/speed));
    Test x(anti,depth,10,phase,128,TEST_LIMIT);
    x.pipe.frame(2.);
    int next = phase;
    auto until = [&](int t) {
        while (next < t) {
            x.render(next);
            next += block;
        }
    };
    auto add = [&](int count, int t) {
        until(t);
        x.push(count,t);
    };
    int origin = pause*48;
    if (paired) {
        // A producer resumes only briefly before the second interruption.
        add(size,5526);
        x.pipe.frame(x.clock(5526));
        origin += 5526;
    }
    const int end = origin+4*rate;
    double sum = 0, rms = 0, worst = 0, high = 0;
    int count = 0;
    double min_request = 1, min_queue = 1e6, max_age = 0, motion = 0, max_delta = 0;
    int limited = 0, slowest = -1;
    auto check = [&] {
        const auto s = x.pipe.stats();
        require(!s.dropped && s.slowest >= 1./TEST_LIMIT-1e-8, "queue or stretch limit");
        return s;
    };
    for (int i = 0; i < speed*4; ++i) {
        const int start = origin+i*interval;
        add(size,start);
        x.pipe.frame(x.clock(start));
        if (speed == hz) x.pipe.note_wait(interval*.5/rate);
        while (next < start+interval && next < end) {
            const double waiting = x.pipe.queued_ms();
            const auto prior = x.pipe.audible();
            x.render(next);
            if (hz == 50 && speed == 46 && phase == 1 && depth == 3712 && pause == 225 &&
                !anti && (i == 5 || i == 6 || i == 12 || i == 22 || i == 23 || i == 46 || i == 92))
                std::printf("backlog %d %d %d %.6f %.6f %.6f %.6f\n", paired,i,next-origin,
                            waiting,x.pipe.production(),x.pipe.request,x.pipe.tempo());
            if (next >= origin+2*rate) {
                const double tempo = x.pipe.tempo();
                const double step = (x.pipe.audible()-prior)/double(block);
                motion += step;
                max_delta = std::max(max_delta,std::abs(step-tempo));
                if (x.pipe.limited) {
                    ++limited;
                    max_age = std::max(max_age,(next-start)/48.);
                }
                min_queue = std::min(min_queue,waiting);
                if (x.pipe.request < min_request) {
                    min_request = x.pipe.request;
                    slowest = next;
                }
                if (hz == 50 && speed == 46 && phase == 192 && depth == 4352 &&
                    pause == 150 && !paired && !anti)
                    std::printf("sample %d %d %.9f %.9f %.9f %.9f %.9f %.9f %.9f %d\n",
                                next,next-start,waiting,x.pipe.level(),x.pipe.production(),
                                x.pipe.gap(),x.pipe.request,tempo,step,x.pipe.limited);
                const double error = tempo-double(speed)/hz;
                sum += tempo;
                rms += error*error;
                worst = std::max(worst,std::abs(error));
                high = std::max(high,x.pipe.queued_ms());
                ++count;
            }
            next += block;
        }
    }
    const auto slow = check();
    require(count > 80, "short slow interval");
    // Keep the original fixed-input test. In the separate clock run
    // let the actual queue steer each following deadline by up to 1%.
    constexpr int recovery_seconds = STEER ? 15 : 5;
    std::int64_t deadline = std::int64_t(end)*1000;
    double after_five = 0.;
    for (int i = 0; i < recovery_seconds*hz; ++i) {
        const int t = int(deadline/1000);
        add(size,t);
        x.pipe.frame(x.clock(t));
        const double steer = STEER ? std::clamp((x.pipe.queued_ms()-90.)/90.*.02,-.01,.01) : 0.;
        deadline += std::int64_t(1000.*size*(1.+steer));
        x.pipe.note_wait((deadline/1000-t-size*.5)/rate);
        until(int(deadline/1000));
        if (i+1 == 5*hz) after_five = x.pipe.queued_ms();
    }
    const auto s = check();
    x.taps();
    require(s.played+s.silence == unsigned(x.output), "device count");
    std::printf("%d %d %d %d %d %d %d %llu %llu %llu %llu %.6f %.6f %.6f %.6f %.6f %.6f %.6f "
                "%d %.9f %.9f %.9f %.9f %.9f %d\n",
                hz,speed,phase,depth,pause,paired,anti,
                (unsigned long long)slow.dry,(unsigned long long)slow.silence,
                (unsigned long long)s.dry,(unsigned long long)s.silence,
                sum/count,std::sqrt(rms/count),worst,high,x.pipe.tempo(),x.pipe.queued_ms(),after_five,
                limited,min_request,min_queue,max_age,motion/count,max_delta,slowest);
}
}

int main(int argc, char**) {
    if (argc == 2) {
        run(50,46,192,4352,150,false,false);
        return 0;
    }
    for (int hz : {50,60}) for (int speed : {25,40,46,hz})
        for (int phase : {1,192,768,1023}) for (int depth : {3712,4352,4736})
            for (int pause : {0,100,150,225}) for (bool paired : {false,true})
                for (bool anti : {false,true}) run(hz,speed,phase,depth,pause,paired,anti);
}
