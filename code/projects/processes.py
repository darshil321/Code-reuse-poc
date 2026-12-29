"""Run other programs so that they always end: after a time limit, and when this program is told to stop.

git and gh start helpers of their own. Each program gets a process group, and the whole group is ended, not only its head.
"""

import os
import signal
import subprocess
import sys
import threading

GRACE = 2
_running, _stopping = set(), threading.Event()
_lock = threading.RLock()  # the same thread can be interrupted inside


class Stopped(RuntimeError):
    """This program is ending; nothing new is started."""


def run(command, timeout, **options):
    """Like subprocess.run(). Raises TimeoutExpired after `timeout` seconds, with nothing left running in its group."""
    with _lock:
        if _stopping.is_set():
            raise Stopped(f"{command[0]} was not started")
        process = subprocess.Popen(command, start_new_session=True, **options)
        _running.add(process)
    try:
        output, errors = process.communicate(timeout=timeout)
    except BaseException:
        _end(process)
        _let_go(process)
        raise
    finally:
        with _lock:
            _running.discard(process)
    if process.returncode:  # it may have been killed, and its helpers not
        _end(process)
    return subprocess.CompletedProcess(command, process.returncode, output, errors)


def _end(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):  # it ended by itself
        pass


def _let_go(process):
    """Take back what an ended program holds. A helper that left the group can keep its output open: that is not waited for."""
    try:
        process.communicate(timeout=GRACE)
    except subprocess.TimeoutExpired:
        for pipe in (process.stdin, process.stdout, process.stderr):
            if pipe:
                pipe.close()
        process.wait()


def end_when_told():
    """SIGTERM, Ctrl-C and a closed terminal end this program soon and in order: helpers first, then everything cleans up after
    itself. A signal that whoever started it switched off, as `nohup` does, stays off."""

    def stop(number, _frame):
        stop_all()
        if number == signal.SIGINT:
            raise KeyboardInterrupt
        sys.exit(0)

    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        if signal.getsignal(number) != signal.SIG_IGN:
            signal.signal(number, stop)


def stop_all():
    """End everything that runs, also what other threads started, and start nothing more."""
    _stopping.set()
    with _lock:
        for process in list(_running):
            _end(process)
