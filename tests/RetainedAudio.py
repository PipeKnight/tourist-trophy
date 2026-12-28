"""Verify that unrelated far-future audio cannot change a WSOLA search."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

import AcceptedAudio
from PalTiming import replace
import PushBoundary


def compare(folder, label, pair):
    digest = sha256("\0".join(pair).encode()).hexdigest()
    print(label,digest)
    if label=="history":
        assert digest=="c77e3294809a70c9a1d4c38dce99d786c126808b3f43d20f15075246f4bc5308"
    h,cpp = pair
    h = replace(h,"const { return ring_[","""const {
        if (frame < 0 || std::uint64_t(frame) >= head() || head()-frame > kCapacity) ++expired_reads;
        return ring_[""")
    h = "#include <atomic>\ninline thread_local unsigned long long expired_reads = 0;\n"+h
    h = replace(h,"    PipeStats stats() const;", """    PipeStats stats() const;
    bool searching() const { return stretcher_.stretching(); }""")
    for suffix,text in zip(("hpp","cpp"),(h,cpp),strict=True):
        (folder/("stretch."+suffix)).write_text(text)
    exe = folder/"probe"
    subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O2","-DNDEBUG","-pthread",
                    "-fsanitize=address,undefined","-fno-sanitize-recover=all","-I",folder,
                    folder/"stretch.cpp",Path(__file__).with_suffix(".cpp"),"-o",exe],check=True)
    result = subprocess.run([exe],stdout=subprocess.PIPE,text=True,timeout=60)
    if result.returncode:
        print(result.stdout[-1000:])
        result.check_returncode()
    rows = result.stdout.splitlines()
    changes = []
    assert len(rows)==58
    for line in rows[:40]:
        reset,prefix,size,taken,mismatch = map(int,line.split())
        keep = 0 if reset or label in ("stock","paired") else min(prefix,640)
        assert taken==131072-8192-keep
        if mismatch>=0:
            assert not reset
            changes.append((prefix,size,mismatch))
    print(label,"mismatches",len(changes),changes)
    for row in rows[40:48]:
        print(label,row)
        key,step,first,expired = row.split()
        assert key=="alternate"
        if label in ("history","bounded","reported","relative"):
            assert first=="-1" and expired=="0"
    for i,row in enumerate(rows[48:56]):
        print(label,row)
        key,paused,resets,first,expired = row.split()
        assert (key,paused,resets)==("variable" if i<4 else "aligned","160","8")
        if label in ("history","bounded","reported","relative"):
            assert expired=="0"
            if i>=4 or label=="relative":
                assert first=="-1"
            elif i==0:
                assert first=="418"  # Unaligned origin remains a separate failure.
    for n,row in zip((800,960),rows[56:],strict=True):
        print(label,row)
        assert row.startswith(f"guarded {n} ") and row.endswith(" 0")
        if label in ("bounded","reported","relative"):
            assert row.split()[-2]=="0"
        elif label=="stock" and n==800:
            assert int(row.split()[-2])>0
    return changes,rows[56:]


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    host = Path(sys.argv[1])
    h,cpp = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    revised = replace(cpp,"    std::int64_t keep = read_;",
                      """    // A plain copy can enter the search on the next request.
    std::int64_t keep = std::max(earliest_, read_ - kSeek);""")
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        old,base = compare(work,"stock",(h,cpp))
        paired,control = compare(work,"paired",PushBoundary.paired(h,cpp))
        new,retained = compare(work,"retain",PushBoundary.paired(h,revised))
        # A step at the left search boundary can put the next continuation
        # 128 frames behind the old nominal position. Preserve enough for
        # a switch back to direct copying followed by a fresh search.
        history = replace(revised,
            "    if (stretching_) keep = std::min<std::int64_t>(cont_, static_cast<std::int64_t>(std::floor(nom_)) - kSeek - 8);",
            """    if (stretching_) {
        const auto nom = static_cast<std::int64_t>(std::floor(nom_));
        keep = std::max(earliest_, std::min(cont_, nom - kSeek + kHop) - kSeek);
    }""")
        final,actual = compare(work,"history",PushBoundary.paired(h,history))
        assert len(old)==20 and old==paired and not new and not final
        # Dropped pushes change stock's clock, so compare only paired versions here.
        assert control==retained==actual
        # A partial final search can advance the nominal cursor beyond
        # the last available sample. Bound public accounting only, preserving
        # the search phase, controller input and sample sequence.
        bounded = replace(history,
            "    position_.store(stretcher_.position(), std::memory_order_relaxed);\n    std::lock_guard<std::mutex> lock(stats_mutex_);\n    stats_.played",
            """    const double consumed = std::min(stretcher_.position(), double(stretcher_.head()));
    position_.store(consumed, std::memory_order_relaxed);
    std::lock_guard<std::mutex> lock(stats_mutex_);
    stats_.played""")
        bounded = replace(bounded,"stats_.consumed = stretcher_.position() - stats_.discarded;",
                          "stats_.consumed = consumed - stats_.discarded;")
        assert bounded.count("const double before = stretcher_.position();")==2
        bounded = bounded.replace("const double before = stretcher_.position();",
                                  "const double before = position_.load(std::memory_order_relaxed);")
        changed,capped = compare(work,"bounded",PushBoundary.paired(h,bounded))
        assert not changed
        # Clamping the producer's position changes the drop decision on
        # refill after the negative observation. Keep that failed control.
        assert actual[0].split()[3:5]==["1669312","173888"]
        assert capped[0].split()[3:5]==["1669472","173728"]
        assert actual[0].split()[-3]!=capped[0].split()[-3] and actual[1]==capped[1]
        reported_h = replace(h,
            "double queued_ms() const { return (static_cast<double>(stretcher_.head()) - position_.load(std::memory_order_relaxed)) / (kRate / 1000.0); }",
            """double queued_ms() const {
        const double depth = static_cast<double>(stretcher_.head()) - position_.load(std::memory_order_relaxed);
        return depth > 0.0 ? depth / (kRate / 1000.0) : 0.0;
    }""")
        # Keep the nominal cursor for the drop guard. On a timeline change
        # charge all audio after the last reported consumption as discarded.
        reported = replace(bounded,"position_.store(consumed, std::memory_order_relaxed);",
                           "position_.store(stretcher_.position(), std::memory_order_relaxed);")
        assert reported.count("stats_.discarded += stretcher_.position() - before;")==2
        reported = reported.replace("stats_.discarded += stretcher_.position() - before;",
                                    "stats_.discarded = stretcher_.position() - stats_.consumed;")
        reported = reported.replace("    const double before = position_.load(std::memory_order_relaxed);\n","")
        changed,public = compare(work,"reported",PushBoundary.paired(reported_h,reported))
        assert not changed
        for before,after in zip(actual,public,strict=True):
            assert before.split()[:-2]==after.split()[:-2]
        # Isolate the different frame origins after a flush. Change the
        # accumulator only; the physical ring still uses absolute indices.
        local_h = replace(reported_h,"stretching_ ? nom_ :", "stretching_ ? earliest_ + nom_ :")
        local_cpp = replace(reported,"nom_ = static_cast<double>(read_);",
                            "nom_ = static_cast<double>(read_ - earliest_);")
        assert local_cpp.count("static_cast<std::int64_t>(std::floor(nom_))")==2
        local_cpp = local_cpp.replace("static_cast<std::int64_t>(std::floor(nom_))",
                                      "earliest_ + static_cast<std::int64_t>(std::floor(nom_))")
        shifted,relative = compare(work,"relative",PushBoundary.paired(local_h,local_cpp))
        assert not shifted
        print("guarded rows changed with relative positions",sum(x!=y for x,y in zip(public,relative)))
        AcceptedAudio.test(work,"retain",(h,revised),None)
        AcceptedAudio.test(work,"history",(h,history),None)
