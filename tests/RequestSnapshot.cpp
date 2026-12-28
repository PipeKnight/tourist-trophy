// Enumerate producer progress between the individual loads of a device
// request. Test the decision snapshot only: pull() can see newer audio.
#include "stretch.hpp"
#include <array>
#include <cstdio>
#include <stdexcept>

namespace {
constexpr unsigned initial = 4352;
ps2sound::SoundPipe* active;
std::array<std::int16_t,initial*2> data{};
unsigned mask, visited, published, retries, load;
bool empty;
double expected;

void check(bool condition) {
    if (!condition) throw std::runtime_error("inconsistent decision snapshot");
}
}

void after_load(unsigned point) {
    check(point == load);
    load = (load+1)%4;
    const unsigned bit = 1u << (4*retries+point);
    if (mask & bit) {
        visited |= bit;
        const double now = 1. + (4*retries+point+1)/1000.;
        if (empty && point%2) {
            active->push(data.data(),0,now);
        } else {
            ++published;
            expected = now;
            active->push(data.data(),32,now);
        }
    }
    if (point == 3) ++retries;
}

int main() try {
    unsigned count = 0, repeated = 0;
    for (bool gaps : {false,true}) for (unsigned m=0; m<256; ++m) {
        ps2sound::SoundPipe p;
        active = &p;
        p.push(data.data(),initial,1.);
        mask=m;
        empty=gaps;
        expected=1.;
        visited=published=retries=load=0;
        std::array<std::int16_t,2048> out{};
        p.render(out.data(),1024,1.03);
        if (visited != mask) continue;  // A second pass was not needed.
        if (p.decision_head != initial+32*published || p.stamp() != expected) {
            std::printf("mismatch mask=%u empty=%d head=%llu/%u time=%.4f/%.4f\n",m,gaps,
                        static_cast<unsigned long long>(p.decision_head),initial+32*published,p.stamp(),expected);
            return 42;
        }
        check(retries>=1 && retries<=3 && load==0);
        check(p.stats().played==1024 && !p.stats().dropped);
        ++count;
        repeated += retries==3;
    }
    std::printf("%u reachable schedules, %u with two advances during the request\n",count,repeated);
    // At least one real write on pass one is needed to reach pass two.
    // All real: 1+15*16. Empty at points 1,3: 4+12*16.
    check(count==437 && repeated==15*15+12*12);
} catch (const std::exception& e) {
    std::puts(e.what());
    return 1;
}
