"""Interrupt only this test's setup tree at Ninja's first EE compilation."""
from contextlib import contextmanager
import os
import signal
import subprocess
import sys
import time


@contextmanager
def windows_build(command, root):
    import ctypes as c

    class Accounting(c.Structure):
        # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
        _fields_ = [("times", c.c_uint64 * 4), ("faults", c.c_uint32), ("total", c.c_uint32),
                    ("active", c.c_uint32), ("terminated", c.c_uint32)]

    class Limits(c.Structure):
        # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [("times", c.c_uint64 * 2), ("flags", c.c_uint32), ("working_set", c.c_size_t * 2),
                    ("active", c.c_uint32), ("affinity", c.c_size_t), ("priority", c.c_uint32),
                    ("scheduling", c.c_uint32), ("io", c.c_uint64 * 6), ("memory", c.c_size_t * 4)]

    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = c.c_void_p
    job = c.c_void_p(kernel.CreateJobObjectW(None, None))
    if not job.value:
        raise c.WinError(c.get_last_error())

    def counts():
        info = Accounting()
        if not kernel.QueryInformationJobObject(job, 1, c.byref(info), c.sizeof(info), None):
            raise c.WinError(c.get_last_error())
        return info

    def stop():
        if not kernel.TerminateJobObject(job, 1):
            raise c.WinError(c.get_last_error())
        deadline = time.monotonic() + 60
        while (info := counts()).active:
            if time.monotonic() >= deadline:
                raise TimeoutError(f"{info.active} setup processes still active")
            time.sleep(.01)
        print(f"Setup job: {info.total} processes, {info.active} active after interruption", flush=True)

    # The launcher must not spawn a single worker before assignment. Keep the
    # gate blocked on stdin until Windows owns all descendants through the job.
    gate = ("import subprocess,sys\n"
            "if sys.stdin.buffer.read(1) != b'1': sys.exit(2)\n"
            "sys.exit(subprocess.call(sys.argv[1:], stdin=subprocess.DEVNULL))")
    try:
        limits = Limits(flags=0x2000)  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits)):
            raise c.WinError(c.get_last_error())
        with subprocess.Popen([sys.executable, "-I", "-S", "-c", gate, *command], cwd=root,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as child:
            # Use the process handle held by Popen throughout, never a PID snapshot.
            if not kernel.AssignProcessToJobObject(job, c.c_void_p(int(child._handle))):
                raise c.WinError(c.get_last_error())
            try:
                child.stdin.write(b"1")
                child.stdin.flush()
                yield child, stop
            finally:
                if counts().active:
                    stop()
    finally:
        kernel.CloseHandle(job)


@contextmanager
def posix_build(command, root):
    with subprocess.Popen(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          start_new_session=True) as child:
        yield child, lambda: os.killpg(child.pid, signal.SIGKILL)


def interrupt(command, root):
    spawn = windows_build if os.name == "nt" else posix_build
    with (root / "interrupted.log").open("wb", buffering=0) as stream, spawn(command, root) as (child, stop):
        for line in child.stdout:
            stream.write(line)
            if b"Building CXX object" in line and b"unit_" in line:
                stop()
                break
        else:
            raise RuntimeError("Did not reach compilation of the game")
        if child.wait(timeout=60) == 0:
            raise RuntimeError("Expected an interrupted process")
        stream.write(child.communicate(timeout=60)[0])
