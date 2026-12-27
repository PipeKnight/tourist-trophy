// The producer is already slow when it misses another deadline.
// The device keeps consuming blocks at 48 kHz on a shared virtual clock.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
void run(int hz, int speed, int phase, int device, int pause, bool anti) {
    const int size = rate/hz;
    const int interval = int(std::lround(double(rate)/speed));
    ps2sound::SoundPipe pipe(ps2sound::PipeConfig{true, TEST_LIMIT});
    if (TEST_LIMIT > 5) pipe.enable_scale_recovery();
    int next = phase, input = 0, output = 0;
    std::array<short,2048> data;
    auto until = [&](int t) {
        while (next < t) {
            pipe.render(data.data(),device,Test::clock(next));
            next += device;
            output += device;
        }
    };
    auto produce = [&](int t) {
        until(t);
        for (int i = 0; i < size; ++i) {
            const int v = ((input++ % 31001) * 7919) % 31001 - 15500;
            data[i*2] = short(v);
            data[i*2+1] = short(anti ? -v : v/2);
        }
        pipe.push(data.data(),size,Test::clock(t));
        pipe.frame(Test::clock(t));
    };
    const int stop = speed*3*interval;
    for (int t = 0; t < stop; t += interval) produce(t);
    until(stop);
    const auto before = pipe.stats();
    const double queue = pipe.queued_ms();
    require(before.played && !before.dropped, "bad slow startup");
    pipe.device_tap.on = pipe.heard_tap.on = true;
    const int start = output;
    int t = stop+pause*48;
    until(t);
    const auto during = pipe.stats();
    for (int i = 0; i < 5*hz; ++i) {
        produce(t);
        const int dt = int(std::lround(size*(1.+std::clamp((pipe.queued_ms()-90)/90*.02,-.01,.01))));
        pipe.note_wait((dt-size*.5)/rate);
        t += dt;
    }
    until(t);
    std::vector<short> heard, mixed;
    pipe.device_tap.take(mixed);
    pipe.heard_tap.take(heard);
    const auto end = pipe.stats();
    require(!end.dropped && end.pushed == unsigned(input) && end.slowest >= 1./TEST_LIMIT-1e-8,
            "slow pause limit");
    require(heard.size() == 2u*(output-start) && mixed.size() == 2*(end.played-before.played) &&
            heard.size()-mixed.size() == 2*(end.silence-before.silence) &&
            (heard.size() != mixed.size() || heard == mixed), "slow pause taps");
    std::printf("%d %d %d %d %d %d %.6f %llu %llu %llu %llu %llu %llu %.6f %.6f\n",
                hz,speed,phase,device,pause,anti,queue,
                (unsigned long long)before.dry,(unsigned long long)before.silence,
                (unsigned long long)during.dry,(unsigned long long)during.silence,
                (unsigned long long)end.dry,(unsigned long long)end.silence,
                pipe.tempo(),pipe.queued_ms());
}
}

int main() {
    for (int hz : {50,60}) for (int speed : {40,46})
        for (int device : {256,480,512,1024}) for (int phase : {1,device/4,device/2,device-1})
            for (int pause : {0,20,40,80,150}) for (bool anti : {false,true})
                run(hz,speed,phase,device,pause,anti);
}
