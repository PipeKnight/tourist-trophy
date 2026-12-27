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
    if mode in ("hop","two","recent"):
        source = variant(source,"cadence")
        # With six fast fields behind us, do we need to keep a full
        # search *and* another output block beyond this request?
        minimum = {"hop":"Stretcher::lookahead() + Stretcher::kHop",
                   "two":"2 * frames", "recent":"Stretcher::lookahead()"}[mode]
        source = replace(source,"actual >= frames + Stretcher::lookahead())))",
                         "actual >= "+minimum+")))")
        return source
    if mode in ("settled","short","cadence"):
        # A long historical gap can still dominate the reserve after
        # normal production has resumed. Test a recent rate sample before
        # releasing headroom. Keep the 5x control unchanged.
        source = reserve(source,"guard")
        source = replace(source,"    const double measured = speed_over(kWindow);", """
    bool regular = marks_count_ > 6;
    for (int i = 0; regular && i < 6; ++i) {
        const double seconds = back(i).alive - back(i+1).alive;
        const double count = back(i).pushed - back(i+1).pushed;
        regular &= seconds > 0. && seconds <= .020 && count >= seconds*kRate;
    }
    recent_ok_.store(regular, std::memory_order_relaxed);
    const double measured = speed_over(kWindow);""")
        source = replace(source, "            if (!stretcher_.stretching() && frames == 1024 && refilled)",
                         """            if (frames == 1024 && !stretcher_.stretching() && (refilled ||
                (config_.max_ratio > 5. && recent_ok_.load(std::memory_order_relaxed) &&
                 rate_.load(std::memory_order_relaxed) >= kHealthy && age >= 0. && age < .022 &&
                 actual >= frames + Stretcher::lookahead())))""")
        if mode != "settled":
            # A request with more than a hop beyond the search window
            # already has limited protection. Avoid overriding a normal
            # initial tempo reduction for an on-time field.
            source = replace(source,"if (anticipate) tempo = 1. / config_.max_ratio;",
                             """if (anticipate && (tempo == 1. || actual <= frames + Stretcher::lookahead()))
                tempo = 1. / config_.max_ratio;
            else stretcher_.quiet_head = 0;""")
        if mode == "cadence":
            source = replace(source,"if (anticipate && (tempo == 1. || actual <= frames + Stretcher::lookahead()))",
                             """if (anticipate && (tempo == 1. || tempo < .90))""")
        return source
    if mode in ("window","block","full"):
        source = reserve(source,"guard")
        if mode != "window":
            source = replace(source, "actual >= config_.target_ms * 48 && actual >= frames + Stretcher::lookahead();",
                             "actual >= frames + Stretcher::lookahead();")
        if mode != "block":
            source = replace(source,"actual >= (kFloorMs + gap * 1000.) * 48;",
                             "actual >= frames + Stretcher::lookahead();")
        return source
    if mode in ("early","confirmed","partial","burst","deadline","plain","guard"):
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
        "guard":"(age <= std::clamp(gap+.002,.022,.040) || (age >= .032 && tempo == 1.))",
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
    if mode in ("burst","deadline","plain","guard"):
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


def jitter(work, *, nearby=False, warm=64):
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
            if (!inverse && ((gap==10 && depth==4128 && spacing==864 && phase==48 && delay==512) ||
                    (gap==21 && depth==3872 && spacing==848 && phase==24 && delay==128))) {
                if (t<15000 || t>rate-3200)
                    std::fprintf(stderr,"probe %d %d %d %d %.8f %.4f %d\n",warm,depth,t,x.input,
                                 x.pipe.tempo(),x.pipe.queued_ms()*48,x.mismatch);
            }
        }
        x.taps();
        const auto s = x.pipe.stats();
        require(!s.dropped && !s.dry && !s.silence && s.slowest >= 1./7-1e-8, "jitter loss or cap");
        std::printf("%d %d %d %d %d %d %d %.8f %.6f\n",inverse,gap,depth,
            spacing,phase,delay,x.mismatch,x.pipe.tempo(),x.pipe.queued_ms());
    }
}
""")
    if nearby:
        body = cpp.read_text()
        for a,b in (("3712,3840,4096,4128,4736,5120","3744,3872,4000,4064,4992,5088"),
                    ("864,960,1024","848,880,928,1008"), ("1,48,192,512","24,72,160,368"),
                    ("0,32,96,256,512,960,1440,1920","0,16,128,384,720,928,992,1536")):
            body = replace(body,a,b)
        cpp.write_text(body)
    exe = work/("jitter.exe" if sys.platform=="win32" else "jitter")
    subprocess.run(["clang++", "-std=c++20", "-ffp-contract=off", "-O3", "-DNDEBUG",
                    f"-DPRIME_BLOCKS={warm}", "-I", work, work/"stretch.cpp", cpp, "-o", exe], check=True)
    rows = subprocess.check_output([exe], text=True, timeout=120).splitlines()
    data = {}
    for line in rows:
        *k,diff,tempo,queue = line.split()
        data[tuple(map(int,k))] = (int(diff),float(tempo),float(queue))
    assert len(data) == len(rows) == (4608 if nearby else 3456)
    return data


def check(host):
    files = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        header, base = CheckUnity.candidate(*files,True)
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        CheckSeven.stage(Path(__file__).parent,work,"PalTiming")
        compile_test = runpy.run_path(str(work/"PalTiming.py"))["compile_and_run"]
        controls = {}
        for mode in ("stock","unity","hop","two","recent"):
            h = files[0] if mode=="stock" else header if mode == "unity" else extra(header)
            if mode not in ("stock","unity"):
                h = replace(h,"    std::atomic<bool> fast_start_", """    std::atomic<bool> recent_ok_{false};
    std::atomic<bool> fast_start_""")
                h = replace(h,"        fast_start_.store(false,", """        recent_ok_.store(false, std::memory_order_relaxed);
        fast_start_.store(false,""")
            (work/"stretch.hpp").write_text(("" if mode=="stock" else "#define QA_PAIRED_PLAYBACK\n")+h)
            cpp = files[1] if mode=="stock" else variant(base,mode)
            print(mode,hashlib.sha256((h+"\0"+cpp).encode()).hexdigest())
            (work/"stretch.cpp").write_text(cpp)
            for warm in (64,32):
                table = compile_test(work,mode,"FirstRefill",warm)
                lost = [k for k,v in table.items() if v[0]]
                if mode=="unity":
                    assert len(lost)==56 and sum(v[1] for v in table.values())==244736
                for nearby in (False,True):
                    samples = jitter(work,nearby=nearby,warm=warm)
                    print(mode,warm,"Jitter exact",sum(v[0]<0 for v in samples.values()),"of",len(samples),
                          "peak queue",max(v[2] for v in samples.values()))
                    if mode=="unity" and not nearby and warm==64:
                        assert sum(v[0]<0 for v in samples.values())==1976
                    for label in ("stock","unity"):
                        if (label,warm,nearby) not in controls:
                            continue
                        ref,before = controls[label,warm,nearby]
                        assert ref.keys()==samples.keys() and before.keys()==table.keys()
                        worse = [k for k,v in table.items() if v[1] > before[k][1] or v[2] < min(.999,before[k][2])]
                        changed = [k for k,v in samples.items() if v[0] >= 0 and ref[k][0] < 0]
                        slower = [k for k,v in samples.items() if v[1] < min(.999,ref[k][1])]
                        print(mode,"vs",label,"refill regressions",len(worse),"changed",len(changed),
                              "slower",len(slower),"new mismatches by delay",Counter(k[-1] for k in changed))
                        print("Slower by gap and delay",Counter((k[1],k[5]) for k in slower),
                              "exact both",sum(ref[k][0]<0 and samples[k][0]<0 for k in slower),
                              "new exact",sum(ref[k][0]>=0 and samples[k][0]<0 for k in slower))
                        for k in changed[:2]+slower[:2]:
                            print("Difference",k,ref[k],samples[k])
                    controls[mode,warm,nearby] = samples,table


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    check(Path(sys.argv[1]))
