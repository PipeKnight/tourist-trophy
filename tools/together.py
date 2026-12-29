"""Start the parts of the setup so that they end with it. A closed launcher ends only the program it started; the compiler or the game that prepares
itself unseen would go on for minutes, with nothing on the screen to say so.

No part reads from the standard input, and every start whose output goes elsewhere says so. On Windows the number of the input can be useless, for example
after a console was closed; Python copies it for the new program, and Windows answers "[WinError 50] The request is not supported"."""
from contextlib import contextmanager
import os
import signal
import stat
import subprocess
import sys
import threading

_job = None


def below(root):
    """Every process that root started, directly or through others."""
    if os.path.isdir("/proc/self"):
        pairs = []
        for entry in os.listdir("/proc"):
            if entry.isdigit():
                try:
                    with open(f"/proc/{entry}/stat", "rb") as f:
                        pairs.append((int(entry), int(f.read().rpartition(b")")[2].split()[1])))
                except OSError:
                    pass  # it has just ended
    else:
        ps = subprocess.Popen(["/bin/ps", "-A", "-o", "pid=,ppid="], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
        pairs = [tuple(map(int, line.split())) for line in ps.communicate()[0].splitlines()]
        pairs = [pair for pair in pairs if pair[0] != ps.pid]
    found, more = set(), {root}
    while more := {pid for pid, parent in pairs if parent in more} - found:
        found |= more
    return found


def end(root):
    """End everything below root. Ninja gives each compiler a process group of its own, so ending one group is not enough. Stopped first,
    or a program could start another one while the list is read."""
    stopped = set()
    while new := below(root) - stopped:
        for pid in new:
            try:
                os.kill(pid, signal.SIGSTOP)
            except OSError:
                pass
        stopped |= new
    for pid in stopped:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def pass_on(lines):
    while data := os.read(lines, 65536):
        try:
            while data:
                data = data[os.write(1, data):]
        except OSError:
            pass  # the setup is gone


def watch(parent, command):
    """Linux and macOS: this small program stands between the setup and the part, and ends the part when the setup is gone."""
    output, passing = {}, None
    if stat.S_ISFIFO(os.fstat(1).st_mode):
        # The setup reads the lines of the part. Once it is gone, the next line would end Ninja by a broken pipe before this program looks, and
        # nobody would know the compilers that Ninja leaves. So the lines go through this program, which goes on reading them.
        lines, ours = os.pipe()
        output = {"stdout": ours, "stderr": ours if os.path.sameopenfile(1, 2) else None}
        passing = threading.Thread(target=pass_on, args=(lines,), daemon=True)
        passing.start()
    part = subprocess.Popen(command, **output)
    if output:
        os.close(ours)
    while True:
        try:
            status = part.wait(0.5)
            break
        except subprocess.TimeoutExpired:
            if os.getppid() != parent:
                end(os.getpid())
                sys.exit(1)
    if passing:
        passing.join(5)
    sys.exit(status if status >= 0 else 128 - status)


def windows_job():
    """Windows ends everything in this job as soon as this process is gone, because nobody else holds the job."""
    global _job
    if _job is not None:
        return
    import ctypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = kernel.GetCurrentProcess.restype = ctypes.c_void_p
    _job = ctypes.c_void_p(kernel.CreateJobObjectW(None, None))
    limits = (ctypes.c_uint32 * 36)()  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, 144 bytes in a 64-bit program
    limits[4] = 0x2000  # LimitFlags: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (_job and kernel.SetInformationJobObject(_job, 9, limits, ctypes.sizeof(limits)) and
            kernel.AssignProcessToJobObject(_job, ctypes.c_void_p(kernel.GetCurrentProcess()))):
        print(f"The parts of the setup are not tied together (Windows error {ctypes.get_last_error()})", file=sys.stderr)


def let_go():
    """After the setup: what is started from now on, such as the player's editor for keys.ini, may outlive this program."""
    if _job:
        import ctypes
        ctypes.WinDLL("kernel32").SetInformationJobObject(_job, 9, (ctypes.c_uint32 * 36)(), 144)


@contextmanager
def started(command, **options):
    """subprocess.Popen for a part of the setup. Leaving the block early, also by Ctrl+C, ends the part."""
    options.setdefault("stdin", subprocess.DEVNULL)
    if os.name == "nt":
        windows_job()
        part = subprocess.Popen(command, **options)
    else:
        part = subprocess.Popen([sys.executable, "-I", "-S", "-B", __file__, str(os.getpid()), *map(str, command)], start_new_session=True, **options)
    try:
        yield part
    finally:
        if part.poll() is None:
            if os.name == "nt":
                part.kill()
            else:
                end(part.pid)
                part.kill()
        part.wait()


def run(command, timeout=None, **options):
    """subprocess.run(..., check=True) for a part of the setup."""
    with started(command, **options) as part:
        status = part.wait(timeout)
    if status:
        raise subprocess.CalledProcessError(status, command[0])


if __name__ == "__main__":
    if len(sys.argv) > 2:
        watch(int(sys.argv[1]), sys.argv[2:])
    print(__doc__)
