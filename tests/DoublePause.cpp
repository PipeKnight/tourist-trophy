// Synthetic source and two modeled device schedules. All times are relative
// to the start of the first pause; the input is grouped between requests.
#define REFILL_TEST
#include "PalTiming.cpp"

namespace {
constexpr double irregular[] = {2,22,42,62,82,102,122,142,162,192,212,232,252,
                                272,292,322,342,362,386,406,425.9,445.6,475.5,495.5,515.5};
constexpr double marks[] = {339.965,347.532,367.298,387.203,407.120,427.063,447.025,
                            466.941,487.038,507.097,527.143};
constexpr int depths[] = {66,266,466,517,565,606,621,821,818,810,800};
constexpr double refill[] = {340.923,342.869,343.468,343.947,344.378,344.809,
                             345.187,345.603,346.149,347.439};

void check(bool anti, int phase, double ratio, bool shorter) {
    ps2sound::SoundPipe p(ps2sound::PipeConfig{true,ratio});
    if (ratio > 5) p.enable_scale_recovery();
    int input = 0, calls = 0;
    std::array<short,2*block> buf;
    const auto at = [](double ms) { return 2+ms/1000; };
    auto add = [&](int n, double t) {
        require(n <= block, "oversized synthetic burst");
        for (int i = 0; i < n; ++i,++input) {
            const auto v = short(int((unsigned(input)*7919u)%31001)-15500);
            buf[2*i] = v;
            buf[2*i+1] = anti ? -v : short(v/2+input%2003);
        }
        p.push(buf.data(),n,at(t));
    };
    for (int n : {1024,1024,1024,1024,77}) add(n,-667.696);
    for (int i = 0; i <= 65; ++i) {
        const double t = i == 65 ? -1.189 : -667.696+10*i;
        add(block,t);
        p.frame(at(t));
        p.render(buf.data(),block,at(t));
    }
    add(192,0);
    require(p.queued_ms()*48 == 4365 && !p.stats().stretched, "initial depth");
    p.device_tap.on = p.heard_tap.on = true;
    const double cut = shorter ? 74.632 : 0;
    int made17 = -1;
    auto until = [&](double ms) {
        while (phase || calls < 25) {
            const double t = phase ? phase+calls*block/48. : irregular[calls];
            if (t > ms) break;
            const auto before = p.stats().played;
            p.render(buf.data(),block,at(t));
            if (++calls == 17) made17 = int(p.stats().played-before);
        }
    };
    until(115.122);
    require(calls == 6, "first pause");
    if (ratio == 5) require(std::abs(p.queued_ms()*48-1497.8)<1e-5, "first drain");
    add(768,115.333);
    p.frame(at(115.333));
    p.note_wait((224.632-cut)/1000);
    until(marks[0]-cut);
    const auto dry = p.stats().dry;
    const auto left = p.queued_ms()*48;
    int matched = 0;
    for (int i = 0; i <= 10; ++i) {
        if (i == 1) {
            for (int j = 0; j < 10; ++j) {
                until(refill[j]-cut);
                add(j == 9 ? 672 : 32,refill[j]-cut);
            }
        } else if (i > 1) {
            const double t = marks[i-1]+(i%2 ? 7.5 : 1.8)-cut;
            until(t);
            add(field,t);
        }
        until(marks[i]-cut);
        if (i) p.frame(at(marks[i]-cut));
        matched += std::nearbyint(double(float(p.queued_ms()))*10) == depths[i];
    }
    const auto s = p.stats();
    std::vector<short> mixed, heard;
    p.device_tap.take(mixed);
    p.heard_tap.take(heard);
    require(!s.dropped && s.slowest >= 1/ratio-1e-8 &&
            heard.size() == unsigned(2*calls*block) && mixed.size()+2*s.silence == heard.size() &&
            (s.silence || mixed == heard), "device accounting");
    std::printf("pair %d %d %.2f %d calls %d reserve %.5f made17 %d dry %llu missing %llu marks %d\n",
                anti,phase,ratio,shorter,calls,left,made17,(unsigned long long)s.dry,
                (unsigned long long)s.silence,matched);
    if (shorter) { require(!s.dry, "short control"); return; }
    if (ratio == 5) {
        require(s.silence == 2560 && s.dry == 1 && dry == 1, "initial underrun");
        const int offset = 2*(15*block+512);
        require(std::equal(mixed.begin(),mixed.begin()+offset,heard.begin()) &&
                std::all_of(heard.begin()+offset,heard.begin()+offset+5120,[](short v){return !v;}) &&
                std::equal(mixed.begin()+offset,mixed.end(),heard.begin()+offset+5120),
                "partial device block or restart");
        if (!phase) require(calls == 25 && matched == 11, "irregular depth fit");
    } else {
        const int expected = ratio != 5.25 || phase >= 4 ? 1024 : phase <= 1 ? 0 : 512;
        require(!dry && made17 == expected && s.dry == unsigned(expected < block),
                "first callback after refill");
        if (!phase && ratio == 5.25) require(s.silence == 2048,"5.25 refill silence");
    }
}
}

int main() {
    for (bool anti : {false,true}) for (int phase = 0; phase <= 5; ++phase) {
        for (double ratio : {5.,5.25,5.5,6.,8.}) check(anti,phase,ratio,false);
        if (phase) check(anti,phase,5,true);
    }
    std::puts("70 paired interruptions including 10 shorter controls passed");
}
