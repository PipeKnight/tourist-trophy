"""Reproduce the three late tempo changes with the original input and another 16 requests."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

import CheckRefill
import CheckUnity
import DeadlineMatrix
import LoadChange
from PalTiming import replace
import PreviewReserve
import PlainPlayback


def simulate(work,label,pair,*,interruption=False,recent=16):
    h, cpp = LoadChange.probes(*pair,label)
    copying = "false" if label == "stock" else "stretcher_.preview"
    h = replace(h,"    double request = 1.;","""    bool copying() const { return """ + copying + """; }
    double pace_limit() const { return pace_limit_ms_; }
    bool active() const { return stretcher_.stretching(); }
    double request = 1.;""")
    h = replace(h, "const { return ring_[", """const {
        if (frame < 0 || std::uint64_t(frame) >= head() || head()-frame > kCapacity) std::abort();
        if (std::uint64_t(frame) < keep_.load()) ++older_reads;
        return ring_[""")
    h = "#include <cstdlib>\ninline thread_local unsigned long long older_reads = 0;\n"+h
    if interruption:
        # A parked search publishes the direct read position. Record the
        # saved WSOLA position before the next request can restore it.
        h = replace(h, "    bool step(double tempo);", """public:
    double nominal() const { return nom_; }
    double backup() const { return """ + ("reserve_speed" if label in ("plain","retained") else "1.") + """; }
    std::uint64_t keep_point() const { return keep_.load(); }
    std::int64_t copy_point() const { return """ + ("-1" if label=="stock" else "copied") + """; }
private:
    bool step(double tempo);""")
        h = replace(h, "    double request = 1.;", """    double nominal() const { return stretcher_.nominal(); }
    double backup() const { return stretcher_.backup(); }
    std::uint64_t keep_point() const { return stretcher_.keep_point(); }
    std::int64_t copy_point() const { return stretcher_.copy_point(); }
    double request = 1.;""")
    (work/"stretch.hpp").write_text(h)
    (work/"stretch.cpp").write_text(cpp)
    tests = Path(__file__).parent
    test = replace((tests/"PalTiming.cpp").read_text(),
                   "        pipe.render(out.data(), block, clock(t));",
                   r"""        const auto initial = pipe.queued_ms()*48;
        const auto available = input-pipe.audible();
        pipe.render(out.data(), block, clock(t));
        const auto s = pipe.stats();
        const double after = pipe.queued_ms()*48;
        require(std::abs(s.consumed + s.discarded + after - input) < 1e-6, "published position");
        require(pipe.full() == (pipe.queued_ms() > pipe.pace_limit()), "pacing");
        if (t>=0) std::printf("%d %d %.5f %lld %.6f %.6f %d %d %lld %.6f %.6f %.6f %d %llu\n",
            t,input,initial,(long long)available,pipe.request,pipe.tempo(),
            int(pipe.copying()),int(pipe.active()),(long long)(pipe.audible()-output-block),
            after,s.consumed,pipe.pace_limit(),int(pipe.full()),older_reads);
        older_reads = 0;""")
    if interruption:
        return paced_failure(work,label,test,recent)
    (work/"PalTiming.cpp").write_text(test)
    (work/"trace.cpp").write_bytes((tests/"PreviewTrace.cpp").read_bytes())
    exe = work/"trace"
    subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O3","-DNDEBUG","-I",work,
                    work/"stretch.cpp",work/"trace.cpp","-o",exe],check=True)
    run = subprocess.run([exe,label],cwd=work,capture_output=True,text=True,timeout=40)
    print(label,run.stderr.strip())
    run.check_returncode()
    raw = run.stdout.split("start\n")
    assert len(raw)==4 and not raw[0]
    return [[tuple(map(float,line.split())) for line in group.splitlines()] for group in raw[1:]]


def paced_failure(work,label,test,recent):
    # Use the same loops as the failing sweep with exactly one input tuple.
    code = Path(__file__).with_name("PartialField.cpp").read_text()
    key = {16:(0,32,42,21,3712,959,960,224), 17:(0,32,42,10,4736,1,480,224),
           18:(0,32,60,23,4096,959,928,224)}[recent]
    names = ("inverse","warmup","fields","gap","depth","phase","batch","pause")
    guard = " || ".join(f"{n}!={v}" for n,v in zip(names,key,strict=True))
    code = replace(code, "        const auto stamp = ", f"        if ({guard}) continue;\n        const auto stamp = ")
    test = replace(test, "        const auto initial = ", """        const auto saved = pipe.backup();
        const auto reserve = input-pipe.nominal();
        const auto silence = pipe.stats().silence;
        const auto initial = """)
    test = replace(test, '%.6f %.6f %d %llu\\n",', '%.6f %.6f %d %llu %.9f %.9f %llu %lld %llu %llu\\n",')
    test = replace(test, "int(pipe.full()),older_reads);",
                   """int(pipe.full()),older_reads,reserve,saved,(unsigned long long)(s.silence-silence),
            (long long)pipe.copy_point(),(unsigned long long)pipe.keep_point(),
            (unsigned long long)(block-(s.silence-silence)));""")
    (work/"PalTiming.cpp").write_text(test)
    (work/"paced.cpp").write_text(code)
    exe=work/"paced"
    subprocess.run(["clang++","-ffp-contract=off","-std=c++20","-O3","-DNDEBUG","-I",work,
                    "-DPACED_FIELD=1024",f"-DPACED_RECENT={recent}",f"-DTEST_LIMIT={5 if label=='stock' else 7}",
                    work/"stretch.cpp",work/"paced.cpp","-o",exe],check=True)
    lines=subprocess.check_output([exe],text=True,timeout=40).splitlines()
    summary=tuple(map(float,lines[-1].split()))
    assert len(summary)==15 and summary[:8]==key
    rows=[tuple(map(float,s.split())) for s in lines[:-1]]
    assert rows and all(len(row)==20 and 0 <= row[19] <= 1024 for row in rows)
    assert sum(row[16] for row in rows)==summary[12]
    print(label,"paced result",summary[8:])
    return rows, summary


def interruption(work,variants):
    results={name:simulate(work,name,pair,interruption=True) for name,pair in variants}
    reference,old=results["unity"]
    trial,new=results["plain"]
    assert old[12]==0 and new[12]==3072 and old[13]==new[13]==56345
    assert all([x[:2] for x in rows]==[x[:2] for x in trial] for rows,_ in results.values())
    start=26*1024+16*960
    resume=start+224*48+960
    print("PAL producer stop/resume",start,resume)
    print("Each: queue, audible, choice, tempo, preview, WSOLA, next source minus emitted frames, "
          "queue after, consumed, pace ms, full, older reads, reserve before, parked tempo, silence, copied, keep, made")
    for label,(rows,_) in results.items():
        changed=[i for i,(a,b) in enumerate(zip(rows,trial,strict=True)) if a[2:6]!=b[2:6]]
        print(label,"first difference vs plain",changed[:1],
              "full changes",sum(a[12]!=b[12] for a,b in zip(rows,trial,strict=True)),
              "parked requests",sum(a[15]!=1. for a in rows))
        for i,row in enumerate(rows):
            if (start-3*1024<=row[0]<=resume+3*1024 or row[16] or
                (changed and abs(i-changed[0])<=1)):
                print(label,i,*row)


def retained_failures(work,stock,unity,plain):
    import KeepSearch
    retained = KeepSearch.candidate(*stock, True)
    assert sha256("\0".join(retained).encode()).hexdigest()=="5b6f0a41f2d04613bb28439d630cf6b82a478104ce0ad1fdb4492121e6c19223"
    for recent,baseline,loss,extra in ((17,"unity",2560,4096),(18,"stock",0,2560)):
        print("Recent fields",recent)
        cases = {"stock":stock,"unity":unity,"plain":plain,"retained":retained}
        data = {n:simulate(work,n,p,interruption=True,recent=recent) for n,p in cases.items()}
        ref,summary = data[baseline]
        after,result = data["retained"]
        assert summary[12]==loss and result[12]==extra and result[-1]==1.
        fields = int(summary[2])
        stop = (fields-recent)*1024 + recent*960
        resume = stop + 48*224
        print("Stop / resume",stop,resume)
        for label,(rows,_) in data.items():
            assert [r[:2] for r in rows]==[r[:2] for r in ref]
            changes = [i for i,(r,s) in enumerate(zip(rows,ref,strict=True)) if r[2:8]!=s[2:8]]
            print(label,"first change vs",baseline,changes[:1])
            for i,r in enumerate(rows):
                if (changes and abs(i-changes[0])<=1) or stop-4*1024 <= r[0] <= resume+1024:
                    print(label,i,*r)


def main(host):
    stock = [(host/("stretch."+s)).read_text() for s in ("hpp","cpp")]
    with patch.object(CheckRefill,"recovered",CheckUnity.recovered):
        unity = CheckUnity.candidate(*stock, True)
    trial = PreviewReserve.candidate(*stock,True)
    assert sha256("\0".join(trial).encode()).hexdigest()=="92027b7d9ce80f2e7bcedcd068472e24b5ef0c9f3abfb1d1b0340d9c52c80788"
    plain = PlainPlayback.candidate(*stock,True)
    assert sha256("\0".join(plain).encode()).hexdigest()=="2be7981620789fd7b16e55fa20166ca006fbac78dbd1a6f791c005261cf3225a"
    with tempfile.TemporaryDirectory() as name:
        variants=(("unity",unity),("deadline",DeadlineMatrix.pinned(*stock,True)),("preview",trial),("plain",plain))
        interruption(Path(name),variants)
        retained_failures(Path(name),stock,unity,plain)
        runs = [simulate(Path(name),label,pair) for label,pair in variants]
        for i in range(3):
            assert (Path(name)/f"preview-{i}.pcm").read_bytes()==(Path(name)/f"plain-{i}.pcm").read_bytes()
    for i,tempo in enumerate((.925926,.922559,.948230)):
        traces = [r[i] for r in runs]
        assert all([v[:2] for v in group]==[v[:2] for v in traces[0]] for group in traces)
        assert traces[2][-17][5]==tempo
        print("Case",i,"end index",len(traces[0])-17)
        print("Each: queue, audible, choice, tempo, preview, WSOLA, next source minus emitted frames, queue after, consumed, pace ms, full, older reads")
        for label,trace in zip(("unity","deadline","preview","plain"),traces,strict=True):
            last = trace[-17]
            print(label,"end",last,"later",trace[-1])
        diff = [j for j,(a,b,c,d) in enumerate(zip(*traces,strict=True)) if b[5:]!=c[5:]]
        assert traces[3][-17][5:8]==(1.,0.,0.)
        assert traces[3][-17][9]==traces[3][-17][3]-1024
        assert traces[3][-1][5]==1.
        for label,trace in zip(("preview","plain"),traces[2:]):
            deltas = [b[10]-a[10] for a,b in zip(trace,trace[1:])]
            print(label,"min consumed step",min(deltas),"backwards",sum(d<0 for d in deltas),
                  "requests reading before keep",sum(row[13]>0 for row in trace))
        print("changed limit / full decisions",*[sum(a[k]!=b[k] for a,b in zip(*traces[2:])) for k in (11,12)])
        if diff:
            print("First difference with deadline",diff[0])
        for j,group in enumerate(zip(*traces,strict=True)):
            if (diff and abs(j-diff[0])<=1) or -21 <= j-len(traces[0]) <= -15:
                print(j,group[0][:2],*[row[2:] for row in group])


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    main(Path(sys.argv[1]))
