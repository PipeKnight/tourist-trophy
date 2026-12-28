// Only an accepted write can change the timestamp for a device request.
#include "stretch.hpp"
#include <algorithm>
#include <array>
#include <atomic>
#include <cstdio>
#include <stdexcept>
#include <thread>
#include <vector>

namespace {
using ps2sound::SoundPipe;
using Frame = std::int16_t;
constexpr int capacity = 1 << 17;
constexpr int block = 1024;
constexpr double time_of(std::uint64_t head) { return 1. + head / 48000.; }

void check(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

void boundary(int depth, int size, int accepted, bool rewind) {
    SoundPipe p;
    std::vector<Frame> data(2*(capacity+1), 1234);
    std::array<Frame,2*block> out{};
    p.push(data.data(),depth,1.);
    p.push(data.data(),size,1.05);
    const auto stats = p.stats();
    check(stats.pushed==unsigned(depth+accepted) && stats.dropped==unsigned(size-accepted),
          "accepted count");
    p.render(out.data(),block,1.06);
    check(p.observed()==stats.pushed && p.stamp()==(accepted ? 1.05 : depth ? 1. : -1.),
          "timestamp for rejected or partial input");
    if (rewind) p.rewind(1.07);
    else {
        p.flush();
        p.render(out.data(),block,1.07);
        p.reset_cadence();
    }
    check(p.queued_ms()==0,"stale queue");
    std::fill(data.begin(),data.end(),-4321);
    p.push(data.data(),4096,1.08);
    p.push(data.data(),0,1.09);
    p.render(out.data(),block,1.10);
    check(p.stamp()==1.08 && p.observed()==stats.pushed+4096,"post-reset age");
    check(std::all_of(out.begin()+192,out.end(),[](Frame v){return v==-4321;}),
          "old audio after reset");
}

void overlap(int step) {
    // Producer encodes the expected end position in every accepted time.
    // Short writes cannot truncate within the pipe's 500 ms drop guard.
    SoundPipe p({false});
    std::array<Frame,2*block> data{},out{};
    std::atomic<bool> start{false}, done{false};
    constexpr unsigned target = 16*capacity;
    std::thread producer([&]{
        unsigned accepted = 0;
        while (!start.load()) std::this_thread::yield();
        while (accepted<target) {
            if (p.queued_ms()>480.) {
                std::this_thread::yield();
                continue;
            }
            p.push(data.data(),step,time_of(accepted+step));
            accepted += step;
        }
        done.store(true);
    });
    start.store(true);
    unsigned reads=0, previous=0;
    while (!done.load() || p.queued_ms()>0) {
        if (p.queued_ms() < 4. && !done.load()) {
            std::this_thread::yield();
            continue;
        }
        p.render(out.data(),256,time_of(256ull*reads++));
        const auto h = p.observed();
        check(h>=previous && h<=target && p.stamp()==time_of(h),"inconsistent concurrent read");
        previous = h;
    }
    producer.join();
    const auto s = p.stats();
    check(s.pushed==target && !s.dropped && s.played==target && reads>=target/256,
          "lost input across wraps");
    std::printf("step %d: %u snapshots, %u frames in 16 ring wraps\n",step,reads,target);
}
}

int main() {
    for (bool rewind : {false,true}) {
        boundary(0,0,0,rewind);
        boundary(4096,0,0,rewind);
        boundary(24000,32,32,rewind);
        boundary(24001,32,0,rewind);
        boundary(32,capacity,capacity-32,rewind);
        boundary(0,capacity+1,capacity,rewind);
    }
    std::puts("12 empty, accepted, dropped, partial and post-reset cases passed");
    for (int step : {1,32,1024}) overlap(step);
}
