"""Use a separate consumer and compare every stereo sample at publication."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckUnity
from PalTiming import replace
import PushBoundary
import SupplyMatrix


hashes = {
    "stock":"2ded61f0c20ebffb7d0f2541bb3df374c2c982843a15fdd51ec00d7823d1d19f",
    "unity":"8c617a11f6bf84c575ec54712a4681df621500daafb56b472e021f1c04742cd8",
    "supply":"b137565ce9efc1cfc7c47d0197c5682cfba05f0e016a743c6f13b7e02b6bca72",
}


def build(work, label, pair, limit):
    h, cpp = PushBoundary.paired(*pair)
    digest = sha256((h+"\0"+cpp).encode()).hexdigest()
    print(label,"paired source",digest)
    assert digest==hashes[label]
    store = "    head_.store(head + n, std::memory_order_release);"
    cpp = "void publish_point(bool);\n"+replace(cpp,store,
            "    publish_point(false);\n"+store+"\n    publish_point(true);")
    (work/"stretch.hpp").write_text(h)
    (work/"stretch.cpp").write_text(cpp)
    exe = work/("probe.exe" if sys.platform=="win32" else "probe")
    subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O3","-DNDEBUG","-pthread",
                    f"-DTEST_LIMIT={limit}",work/"stretch.cpp",work/"test.cpp","-o",exe],check=True)
    rows = subprocess.check_output([exe],text=True,timeout=160).splitlines()
    assert len(rows)==1296*4
    for i in range(0,len(rows),4):
        a,b,c,d = [r.split() for r in rows[i:i+4]]
        assert [int(r[7]) for r in (a,b,c,d)]==[0,1,2,3]
        assert a[:7]==b[:7]==c[:7]==d[:7]
        assert a[8:]==b[8:] and c[8:]==d[8:]
    print(label,"1296 before and 1296 after: full mixed and device PCM and counters matched")


def stage(work):
    tests = Path(__file__).parent
    fixture = replace((tests/"PalTiming.cpp").read_text(),"struct Test {","""std::vector<std::int16_t> reference_mixed, reference_heard;
struct Test {""")
    fixture = replace(fixture,"    void taps() {","    void taps(bool compare = false) {")
    fixture = replace(fixture,'(s.silence || mixed == heard), "tap accounting");',"""
                (s.silence || mixed == heard), "tap accounting");
        if (compare) {
            require(reference_mixed==mixed && reference_heard==heard, "different output samples");
        } else {
            reference_mixed.swap(mixed);
            reference_heard.swap(heard);
        }""")
    (work/"PalTiming.cpp").write_text(fixture)
    code = (tests/"PushBoundary.cpp").read_text()
    # Each rendezvous has an explicit deadline. If the device waits for
    # the suspended producer to finish a push the test must fail.
    code = "#include <chrono>\n#include <semaphore>\n#include <thread>\n"+code
    code = replace(code,"void before_publish() {", """std::binary_semaphore request(0), done(0);
bool after_head;
Test *sample = nullptr;
void publish_point(bool after) {
    if (after!=after_head) return;""")
    code = replace(code,"    read_block(*x, request_tick);", """    sample = x;
    request.release();
    require(done.try_acquire_for(std::chrono::seconds(2)), "consumer blocked");
    sample = nullptr;""")
    code = replace(code,"int main() {","""int main() {
    std::thread device([] {
        for (;;) {
            request.acquire();
            if (!sample) return;
            read_block(*sample,request_tick);
            done.release();
        }
    });""")
    code = replace(code,"for (int point : {0,1,2}) {","""for (int point : {0,1,2,3}) {
        after_head = point>=2;""")
    code = replace(code,"if (point==1) {","if (point==1 || point==3) {")
    code = replace(code,"point==2 || (point==1 && AFTER_HEAD)","after_head")
    code = replace(code,"        x.taps();","        x.taps(point%2);")
    code = code[:code.rindex("}")]+"""    request.release();
    device.join();
}
"""
    (work/"test.cpp").write_text(code)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    supply = SupplyMatrix.pinned(*stock, True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        stage(work)
        for label,pair,limit in (("stock",stock,5),("unity",unity,7),("supply",supply,7)):
            build(work,label,pair,limit)
