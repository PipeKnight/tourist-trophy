// Standalone virtual device checks for the disposable mixer copies.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
using ps2sound::SoundPipe;
using ps2sound::PipeConfig;
constexpr double seconds(int ticks) { return ticks / double(rate); }

void steady(int hz, int speed, int size) {
    SoundPipe pipe;
    std::array<short,2048> data, out;
    data.fill(1000);
    int next = 0, samples = 0;
    const int interval = std::lround(double(rate) / speed);
    const double target = double(speed) / hz;
    double previous = 1, total = 0, square = 0, jump = 0, high = 0;
    for (int tick = 0; tick < 8*rate; tick += size) {
        for (; next <= tick; next += interval) {
            pipe.push(data.data(), rate/hz, seconds(next));
            pipe.frame(seconds(next));
        }
        pipe.render(out.data(), size, seconds(tick));
        const double current = pipe.tempo();
        if (tick >= 2*rate) {
            ++samples;
            total += current;
            square += (current-target)*(current-target);
            high = std::max(high, pipe.queued_ms());
            jump = std::max(jump, std::abs(previous-current));
        }
        previous = current;
    }
    const auto stats = pipe.stats();
    const double mean = total/samples, rms = std::sqrt(square/samples);
    require(!stats.dropped && !stats.dry && high <= 120 && std::abs(mean-target) <= .02 &&
            rms <= (speed == 40 ? .03 : .055) && jump <= (speed == 40 ? .15 : .35) &&
            (hz != speed || (mean == 1 && jump == 0)), "steady speed");
}

void startup(int hz, int size) {
    SoundPipe pipe;
    std::array<short,2048> buf, out;
    buf.fill(500);
    for (int i = 0; i < 3; ++i) {
        pipe.push(buf.data(), rate/hz, double(i)/hz);
        pipe.frame(double(i)/hz);
    }
    for (int i = 0; i < rate*2/5; i += size)
        pipe.render(out.data(), size, 3./hz+seconds(i));
    require(!pipe.stats().played, "premature startup");
    for (int i = 0; i < 4 && !pipe.full(); ++i) {
        pipe.push(buf.data(), rate/hz, .5+double(i)/hz);
        pipe.frame(.5+double(i)/hz);
    }
    pipe.render(out.data(), size, .6);
    require(pipe.stats().played == unsigned(size) && !pipe.stats().dry && !pipe.stats().dropped,
            "startup refill");
}

void stall(int hz, int size, int ms, bool clock, int limit) {
    const int period = rate/hz;
    SoundPipe pipe(PipeConfig{limit != 0, limit ? double(limit) : 5.});
    std::array<short,2048> data, out;
    int sample = 0;
    auto produce = [&](int time) {
        for (int i = 0; i < period; ++i)
            data[2*i] = data[2*i+1] = short(12000*std::sin((sample++ % 120)*6.28318530718/120));
        pipe.push(data.data(), period, seconds(time));
        pipe.frame(seconds(time));
    };
    if (!clock) while (!pipe.full()) produce(0);
    int next = 0, prev = 0, pitch = 0, run = 0, longest = 0;
    std::uint64_t start = 0;
    for (int tick = 0; tick < rate*4; tick += size) {
        while (next <= tick) {
            if (next >= rate && next < rate+48*ms) next = rate+48*ms;
            else if (!clock && pipe.full()) {
                pipe.note_wait(.001);
                next += 48;
            } else {
                produce(next);
                int dt = period/2;
                if (clock) {
                    dt = std::lround(period*(1+std::clamp((pipe.queued_ms()-90)/90*.02,-.01,.01)));
                    pipe.note_wait(seconds(dt-period/2));
                }
                next += dt;
            }
        }
        pipe.render(out.data(), size, seconds(tick));
        if (tick < 3*rate/4) { start = pipe.stats().stretched; continue; }
        for (int i = 0; i < size; ++i) {
            const int v = out[i*2];
            require(v == out[i*2+1] && std::abs(v) <= 18000, "channel or level");
            if (tick+i >= rate && tick+i < rate*2 && prev <= 0 && v > 0) ++pitch;
            prev = v;
            run = v ? 0 : run+1;
            longest = std::max(run,longest);
        }
    }
    const auto s = pipe.stats();
    require(!s.dropped && pipe.tempo() >= .999 && pipe.queued_ms() <= 110 &&
            s.slowest >= 1/pipe.config().max_ratio-1e-5, "stall recovery");
    if (!ms) require(start == s.stretched, "unexpected steady stretch");
    if (ms <= 150 && limit == 5)
        require(!s.dry && longest <= 5 && std::abs(pitch-400) <= 4, "stall pitch or dry");
    if (limit <= 1) require(!s.stretched && s.dry, "disabled stretch");
    if (ms == 900) require(s.dry, "missing starvation");
}

void inspect(Test& x) {
    const auto s = x.pipe.stats();
    const auto& mix = x.pipe.reader();
    require(std::abs(s.pushed-s.consumed-s.discarded-x.pipe.queued_ms()*48) < 1e-6,
            "queue accounting");
    require(mix.bounds(), "source or retained window outside ring");
    if (mix.copying()) {
        require(mix.stretching() && mix.next_source() >= mix.position() &&
                (x.mismatch >= 0 || mix.next_source() == x.output), "copy cursor");
    }
}

void switch_size(bool anti, int size, int gap) {
    Test x(anti,4736,gap,192);
    x.pipe.frame(x.clock(0));
    for (int t = 192; t < 2348; t += block) { x.render(t); inspect(x); }
    const auto s = x.pipe.stats();
    require(s.stretched && !s.dry, "missing slowdown");
    std::array<short,2048> out;
    x.push(field,2348);
    x.pipe.frame(x.clock(2348));
    x.pipe.render(out.data(),size,x.clock(3264));
    require(!x.pipe.reader().copying() && x.pipe.reader().bounds() && !x.pipe.stats().dry,
            "copy active after size change");
    x.pipe.flush();
    x.pipe.render(out.data(),size,x.clock(3264+size));
    require(!x.pipe.reader().copying() && x.pipe.queued_ms() == 0 &&
            !x.pipe.reader().stretching() && x.pipe.reader().bounds(), "flush state");
    const auto reset = x.pipe.stats();
    x.pipe.reset_cadence();
    out.fill(-7000);
    x.pipe.push(out.data(),block,x.clock(5000));
    x.pipe.push(out.data(),block,x.clock(5100));
    x.pipe.push(out.data(),block,x.clock(5200));
    x.pipe.frame(x.clock(5200));
    x.pipe.render(out.data(),block,x.clock(5300));
    require(std::all_of(out.begin()+192,out.end(),[](short n){return n == -7000;}) &&
            std::abs(x.pipe.stats().consumed-reset.consumed-block) < 1e-6 && x.pipe.stats().dry == reset.dry,
            "post-flush data");
}

// Probe the short history boundary and wrap the ring twice during recovery.
void burst(bool anti, int warmup, int phase, double ratio, int pause) {
    std::printf("begin %d %d %d %.2f %d\n",anti,warmup,phase,ratio,pause);
    Test x(anti,4736,10,phase,warmup,ratio);
    x.pipe.frame(x.clock(0));
    x.pipe.note_wait(seconds(pause-37));
    int next = pause;
    int copies = 0, last = -1;
    for (int t = phase; t < pause+6*rate; t += block) {
        while (next <= t) {
            x.push(field,next);
            x.pipe.frame(x.clock(next));
            if (pause == 2348 && next == 2348) next = 2764;
            else if (pause == 2348 && next == 2764) next = 2880;
            else { x.pipe.note_wait(.010); next += field; }
        }
        x.render(t);
        inspect(x);
        if (x.pipe.reader().copying()) ++copies;
        if (x.pipe.reader().stretching()) last = t;
    }
    x.taps();
    const auto s = x.pipe.stats();
    require(s.slowest+1e-8 >= 1/ratio && s.stretched >= s.at_cap && !s.dropped, "cap accounting");
    require(x.pipe.reader().head() > 262144 && x.pipe.tempo() == 1 && last < pause+5*rate,
            "ring wrap or final tempo");
    std::vector<short> tail;
    for (int t = phase + ((pause+6*rate-phase+block-1)/block)*block, i = 0; i < 8; ++i,t += block) {
        while (next <= t) {
            x.push(field,next);
            x.pipe.frame(x.clock(next));
            x.pipe.note_wait(.010);
            next += field;
        }
        x.render(t);
        inspect(x);
    }
    x.pipe.heard_tap.take(tail);
    const auto end = x.pipe.stats();
    require(end.dry == s.dry && end.consumed == s.consumed+8192 && tail.size() == 16384,
            "tail accounting");
    for (int i = 0; i < 8192; ++i) {
        const auto v = x.signal(int(s.consumed)+i);
        require(tail[2*i] == v[0] && tail[2*i+1] == v[1], "tail PCM");
    }
    std::printf("burst %d %d %d %.2f %d %d %llu %llu %d %d\n",anti,warmup,phase,ratio,pause,
                copies,(unsigned long long)s.dry,(unsigned long long)s.silence,x.mismatch,last);
}
}

int main() {
    for (int hz : {50,60}) for (int size : {256,480,512,1024}) {
        for (int speed : {15,25,30,35,38,40,42,45,46,48,50,53,55,57,60})
            if (speed <= hz) steady(hz,speed,size);
        startup(hz,size);
        for (bool clock : {false,true}) for (int ms : {0,60,96,120,150,320,900})
            stall(hz,size,ms,clock,5);
        for (int limit : {0,1,2}) stall(hz,size,150,false,limit);
    }
    std::puts("104 steady, 8 startup and 136 stall cases passed");
    for (bool anti : {false,true}) {
        for (int gap : {10,21,23}) for (int size : {256,480,512,960}) switch_size(anti,size,gap);
        for (int phase : {96,144,192,240,288}) {
            for (int priming : {16,24,25,26,32,48,49,50,51})
                burst(anti,priming,phase,5,2348);
            for (double ratio : {5.,5.25,5.5,6.,8.})
                for (int pause : {2348,7200,10782,15360,43200}) burst(anti,64,phase,ratio,pause);
        }
    }
    std::puts("24 size changes and flushes, 340 double ring wraps and 8192-frame tails passed");
}
