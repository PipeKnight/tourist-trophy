"""Compare low queues after a missed input block with ordinary callback jitter."""
from collections import Counter
import hashlib
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckSeven
import CheckUnity
from PalTiming import replace


def variant(source, mode):
    if mode == "unity":
        return source
    if mode in ("early","confirmed","partial","burst","deadline","plain"):
        return reserve(source,mode)
    floor = {"normal": "5.", "emergency": "config_.max_ratio",
             "resume": "config_.max_ratio", "one": "config_.max_ratio"}[mode]
    source = replace(source, "            const bool start_copy =",
                   """            // No new samples since the previous callback. At most three
            // blocks remain, including the search window. Preserve the
            // outgoing PCM through preview while waiting for the producer.
            if (healthy && frames == 1024 && config_.max_ratio > 5. &&
                dt > 0. && age >= dt && age >= .018 && age < kHeld &&
                waiting_ms * 48 <= 3 * frames)
                tempo = std::min(tempo, 1. / """ + floor + """);
            const bool start_copy =""")
    if mode in ("normal","emergency"):
        return source
    # When the input returns promptly, use the actual unplayed samples
    # to decide whether the provisional WSOLA cursor is still needed.
    gate = "actual >= (kFloorMs + gap * 1000.) * 48" if mode == "resume" else "actual >= Stretcher::lookahead()"
    return replace(source, "            if (!caught_up && tempo > before && stretcher_.stretching()) {",
                   """            const bool cancel = pending && healthy && frames == 1024 &&
                age >= 0. && age < dt && age < .022 && !start && """ + gate + """;
            if (cancel) tempo = 1.;
            if (!cancel && !caught_up && tempo > before && stretcher_.stretching()) {""")


def reserve(source,mode):
    # Estimate the total input gap, including the time between the
    # previous device request and the first new push. Cancelling just
    # because the latest write is recent also cancels a real outage.
    # Only track blocks that start during the fast producer's prelude.
    upper = {
        "early":"age < .024",
        "deadline":"(age <= std::clamp(gap+.002,.022,.040) || age >= .032)",
        "plain":"(age <= std::clamp(gap+.002,.022,.040) || tempo == 1.)",
    }.get(mode,"(age < .024 || age >= .032)")
    amount = "head >= quiet_head + Stretcher::kHop" if mode == "partial" else "head > quiet_head"
    source = replace(source,"            const bool start_copy =", """
            const auto quiet_head = stretcher_.quiet_head;
            const auto quiet_last = stretcher_.quiet_last;
            const auto recent = last_push_.load(std::memory_order_relaxed);
            const bool cancel = pending && healthy && frames == 1024 && quiet_head &&
                """+amount+""" && recent >= quiet_last && recent - quiet_last <= .040 &&
                age >= 0. && age < dt && actual >= (kFloorMs + gap * 1000.) * 48;
            const bool anticipate = !pending && !stretcher_.stretching() && healthy &&
                frames == 1024 && config_.max_ratio > 5. && dt > 0. &&
                age >= dt && age >= .018 && """+upper+""" && age < .050 &&
                actual >= frames + Stretcher::lookahead() && actual <= 3 * frames;
            stretcher_.quiet_head = anticipate ? head : 0;
            stretcher_.quiet_last = recent;
            if (anticipate) tempo = 1. / config_.max_ratio;
            const bool start_copy =""")
    if mode in ("burst","deadline","plain"):
        # A burst of two short fields can lift the historical gap above
        # 25 ms. A full device block and a healthy queue provide a second
        # way to release the provisional reserve.
        source = replace(source,"const bool cancel = pending && healthy && frames == 1024 && quiet_head &&",
                         """const bool burst = head >= quiet_head + frames && actual >= config_.target_ms * 48 &&
                rate_.load(std::memory_order_relaxed) >= kHealthy;
            const bool cancel = pending && frames == 1024 && quiet_head && (burst || (healthy &&""")
        source = replace(source,"recent - quiet_last <= .040 &&","recent - quiet_last <= .040)) &&")
    return replace(source, "            if (!caught_up && tempo > before && stretcher_.stretching()) {",
                   """            if (cancel) tempo = 1.;
            if (!cancel && !caught_up && tempo > before && stretcher_.stretching()) {""")


def extra(header):
    return replace(header, "    bool preview = false;", """    std::uint64_t quiet_head = 0;
    double quiet_last = -1.;
    bool preview = false;""")


def jitter(work):
    # One normal field followed by a late field, then a second of regular
    # production. Compare with the exact same clock on the unmodified trial.
    cpp = work/"jitter.cpp"
    cpp.write_text(r"""#define REFILL_TEST
#include "PalTiming.cpp"
int main() {
    for (bool inverse : {false,true}) for (int gap : {10,21,23})
    for (int depth : {3712,3840,4096,4128,4736,5120})
    for (int spacing : {864,960,1024}) for (int phase : {1,48,192,512})
    for (int delay : {0,32,96,256,512,960,1440,1920}) {
        Test x(inverse,depth,gap,phase);
        x.pipe.frame(x.clock(0));
        x.pipe.note_wait(.010);
        int next = field+delay;
        for (int t = phase; t < rate+delay; t += (t==phase ? spacing : block)) {
            while (next <= t) {
                x.push(field,next);
                x.pipe.frame(x.clock(next));
                x.pipe.note_wait(.010);
                next += field;
            }
            x.render(t);
        }
        x.taps();
        const auto s = x.pipe.stats();
        require(!s.dropped && !s.dry && !s.silence && s.slowest >= 1./7-1e-8, "jitter loss or cap");
        std::printf("%d %d %d %d %d %d %d %.8f %.6f\n",inverse,gap,depth,
            spacing,phase,delay,x.mismatch,x.pipe.tempo(),x.pipe.queued_ms());
    }
}
""")
    exe = work/"jitter"
    subprocess.run(["clang++", "-std=c++20", "-ffp-contract=off", "-O3", "-DNDEBUG",
                    "-I", work, work/"stretch.cpp", cpp, "-o", exe], check=True)
    rows = subprocess.check_output([exe], text=True, timeout=120).splitlines()
    data = {}
    for line in rows:
        *k,diff,tempo,queue = line.split()
        data[tuple(map(int,k))] = (int(diff),float(tempo),float(queue))
    assert len(data) == len(rows) == 3456
    return data


def check(host):
    files = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        header, base = CheckUnity.candidate(*files,True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        CheckSeven.stage(Path(__file__).parent,work,"PalTiming")
        compile_test = runpy.run_path(str(work/"PalTiming.py"))["compile_and_run"]
        for mode in ("unity","burst","deadline","plain"):
            h = header if mode == "unity" else extra(header)
            (work/"stretch.hpp").write_text("#define QA_PAIRED_PLAYBACK\n"+h)
            cpp = variant(base,mode)
            print(mode,hashlib.sha256((h+"\0"+cpp).encode()).hexdigest())
            (work/"stretch.cpp").write_text(cpp)
            table = compile_test(work,mode,"FirstRefill",64)
            lost = [k for k,v in table.items() if v[0]]
            print("By gap, depth, partial, spacing",Counter((k[1],k[2],k[3],k[5]) for k in lost))
            samples = jitter(work)
            if mode == "unity":
                ref, before = samples, table
                assert len(lost) == 56 and sum(v[1] for v in table.values()) == 244736
                assert sum(v[0]<0 for v in samples.values()) == 1976
            worse = [k for k,v in table.items() if v[1] > before[k][1] or v[2] < min(.999,before[k][2])]
            changed = [k for k,v in samples.items() if v[0] >= 0 and ref[k][0] < 0]
            slower = [k for k,v in samples.items() if v[1] < min(.999,ref[k][1])]
            print("First refill regressions",len(worse),worse[:3])
            print("Jitter exact",sum(v[0]<0 for v in samples.values()),"of",len(samples),
                  "new mismatches by delay",Counter(k[-1] for k in changed),
                  "slower",len(slower),"peak queue",max(v[2] for v in samples.values()))
            for k in changed[:3]:
                print("Changed PCM", k,ref[k],samples[k])
            for k in slower[:3]:
                print("Slower", k,ref[k],samples[k])
            print(mode,"rejected" if lost or worse or changed or slower else "passed both checks")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]))
