// Added to a temporary copy of ps2nr's random SPU2 test by ChipContinuity.py.
// Measure the first divergence from uninterrupted output, including the chip
// memory after the run. A second reload tests determinism independently.
namespace {
struct Buffer : ps2::state::Stream {
    std::vector<std::uint8_t> &data;
    std::size_t cursor = 0;
    Buffer(std::vector<std::uint8_t>& bytes, bool saving, bool memory, unsigned version)
        : Stream(saving, memory), data(bytes) { set_version(version); }
    void bytes(void *p, std::size_t size) override {
        if (!size) return;
        auto *ptr = static_cast<std::uint8_t *>(p);
        if (saving()) data.insert(data.end(), ptr, ptr+size);
        else {
            if (size > data.size()-cursor) throw std::runtime_error("short chip snapshot");
            std::memcpy(ptr, data.data()+cursor, size);
        }
        cursor += size;
    }
};

struct Output {
    std::vector<std::int16_t> pcm;
    std::vector<std::uint16_t> ram;
    bool operator==(const Output&) const = default;
};

Output produce() {
    Output result;
    spu2::set_sink([&](const std::int16_t *p, std::size_t n) {
        result.pcm.insert(result.pcm.end(), p, p+2*n);
    });
    iop::run(6144*1024);
    spu2::set_sink(nullptr);
    if (result.pcm.size()!=2048) {
        std::fprintf(stderr,"expected 1024 stereo frames, got %zu\n",result.pcm.size()/2);
        throw std::runtime_error("wrong chip duration");
    }
    result.ram.assign(spu2::ram(),spu2::ram()+(1<<20));
    return result;
}

void overwrite_headers(unsigned core) {
    // The chip has decoded the current block. Simulate a streaming game
    // reusing its RAM before the voice has reached the end of that block.
    // Locate the active block via NAX and write through TSA/DATA.
    const unsigned base = core*0x400;
    std::vector<unsigned> addresses;
    for (unsigned v=0;v<24;++v) {
        const unsigned addr = base+0x1c8+12*v;
        const unsigned nax = (unsigned(get(addr))<<16) | get(addr+2);
        const unsigned start = (nax-1)&0xffff8;
        if (start<0x5000 || std::find(addresses.begin(),addresses.end(),start)!=addresses.end()) continue;
        const unsigned changed = spu2::ram()[start]^0x100;
        reg(base+0x1a8,start>>16);
        reg(base+0x1aa,start&0xffff);
        reg(base+0x1ac,changed);
        if (spu2::ram()[start]!=changed) throw std::runtime_error("SPU2 write did not reach header");
        addresses.push_back(start);
    }
    if (addresses.empty()) throw std::runtime_error("no active blocks to replace");
}

void check_chip(unsigned index) {
    const unsigned seed=index%120;
    iop::reset();
    Rng rng{seed+1};
    fill_ram(rng);
    for (unsigned c=0;c<2;++c) {
        core_setup(rng,c);
        reg(0x400*c+0x19a,0x8080);
        for (unsigned v=0;v<24;++v) voice_setup(rng,c,v);
        reg(0x400*c+0x1a0,0xffff);
        reg(0x400*c+0x1a2,0xff);
    }
    iop::run(800000+seed*10007);
    if (index>=120) overwrite_headers(index/120-1);
    // 0 is an in-process checkpoint. 14 and 15 are test-only stream
    // selectors. No machine-state files are produced or accepted here.
    constexpr unsigned modes[] = {0,13,14,15};
    std::vector<std::uint8_t> saved[4];
    for (unsigned i=0;i<4;i++) {
        Buffer writer(saved[i],true,!i,i ? modes[i] : 13);
        iop::state(writer);
    }
    auto expected = produce();
    for (unsigned i=0;i<4;i++) {
        auto load = [&](bool repeat) {
            Buffer reader(saved[i],false,!i,i ? modes[i] : 13);
            iop::state(reader);
            if (reader.cursor!=saved[i].size()) throw std::runtime_error("trailing data");
            // checkpoint_object swaps the pending event queue out of its
            // single in-memory slot on restore. Re-arm it before advancing.
            if (!i && !repeat) {
                std::vector<std::uint8_t> next;
                Buffer writer(next,true,true,13);
                iop::state(writer);
                if (next!=saved[i]) throw std::runtime_error("transient checkpoint changed");
            }
            return produce();
        };
        auto actual = load(false);
        if (load(true)!=actual) throw std::runtime_error("reload changed result");
        unsigned first=1024, last=0, changed=0, ram=0;
        for (unsigned f=0;f<1024;++f) {
            if (actual.pcm[2*f]!=expected.pcm[2*f] || actual.pcm[2*f+1]!=expected.pcm[2*f+1]) {
                if (!changed) first=f;
                ++changed;
                last=f;
            }
        }
        for (unsigned p=0;p<(1<<20);++p) ram+=actual.ram[p]!=expected.ram[p];
        std::printf("chip %u %u %zu %u %u %u %u\n",index,modes[i],saved[i].size(),first,last,changed,ram);
    }
}
}

int main() {
    if (original_random_mix(1,nullptr)) return 1;
    for (unsigned index=0;index<360;++index) check_chip(index);
}
