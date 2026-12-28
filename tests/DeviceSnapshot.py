"""Verify that callback diagnostics never sample the producer's drop counter."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def device_header(text):
    decl = "    PipeStats stats() const;"
    if text.count(decl) != 1 or "device_stats(" in text:
        raise ValueError("Unexpected SoundPipe API")
    return text.replace(decl, decl + """
    // Called after render. The producer owns dropped_, outside this lock.
    PipeStats device_stats() const {
        std::lock_guard<std::mutex> lock(stats_mutex_);
        return stats_;
    }""")


def check(host, work):
    for suffix, digest in (
            ("hpp", "303a1ec6bd5b69f2676c42ec75e7af80ea28778ec8da5a5061732a799d428496"),
            ("cpp", "461b5c349ee3d8c3f433fd0818979d7f11b62bd6394a1f425a926e6c9c14e6a7")):
        path = host / ("stretch." + suffix)
        source = path.read_text(encoding="utf-8")
        assert hashlib.sha256(source.encode()).hexdigest() == digest
        if suffix == "hpp":
            source = device_header(source)
            print("Device header", hashlib.sha256(source.encode()).hexdigest())
        (work / path.name).write_text(source, encoding="utf-8", newline="\n")
    env = dict(os.environ, TSAN_OPTIONS="halt_on_error=1:exitcode=66")
    for old in (True, False):
        subprocess.run(["clang++", "-std=c++20", "-pthread", "-fsanitize=thread", "-g", "-O1",
                        "-ffp-contract=off", "-I.", "stretch.cpp", Path(__file__).resolve().with_suffix(".cpp"),
                        f"-DALL_STATS={int(old)}", "-o", "snapshot"], cwd=work, check=True)
        result = subprocess.run([work / "snapshot"], cwd=work, env=env, text=True, timeout=60,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        print(result.stdout)
        if old:
            assert result.returncode == 66 and "ThreadSanitizer: data race" in result.stdout
            assert "SoundPipe::push(" in result.stdout and "SoundPipe::stats()" in result.stdout
        else:
            assert result.returncode == 0 and "ThreadSanitizer" not in result.stdout
            assert "4096 device snapshots and 131072 rejected frames passed" in result.stdout


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    with tempfile.TemporaryDirectory() as name:
        check(Path(sys.argv[1]), Path(name))
