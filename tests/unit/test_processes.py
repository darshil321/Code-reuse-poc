"""Programs that this tool starts must not outlive it, nor hold it up."""
import signal
import subprocess
import sys
import threading
import time

import processes
import pytest

SLEEPER = "import subprocess, sys, time; child = subprocess.Popen(['sleep', '60']); print(child.pid, flush=True); time.sleep(60)"


@pytest.fixture(autouse=True)
def not_stopping():
    yield
    processes._stopping.clear()


def alive(pid):
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


def gone(pid):
    end = time.monotonic() + 5
    while alive(pid) and time.monotonic() < end:
        time.sleep(0.02)
    return not alive(pid)


def test_the_result_is_that_of_subprocess_run():
    done = processes.run([sys.executable, "-c", "print('hello'); raise SystemExit(3)"], 10, stdout=subprocess.PIPE, text=True)
    assert (done.stdout, done.returncode) == ("hello\n", 3)
    with pytest.raises(subprocess.CalledProcessError):
        done.check_returncode()


def test_a_time_limit_ends_the_helpers_too(tmp_path):
    with open(tmp_path / "out", "w+") as out:
        with pytest.raises(subprocess.TimeoutExpired):
            processes.run([sys.executable, "-c", SLEEPER], 1.5, stdout=out)
        out.seek(0)
        assert gone(int(out.read()))


def test_stopping_ends_what_other_threads_started(tmp_path):
    outcomes = []
    with open(tmp_path / "out", "w+") as out:
        thread = threading.Thread(target=lambda: outcomes.append(processes.run([sys.executable, "-c", SLEEPER], 60, stdout=out)))
        thread.start()
        while not (tmp_path / "out").read_text().endswith("\n"):
            time.sleep(0.02)
        processes.stop_all()
        thread.join(5)
        assert outcomes[0].returncode == -signal.SIGKILL and gone(int((tmp_path / "out").read_text()))
    with pytest.raises(processes.Stopped):
        processes.run(["true"], 1)


def test_a_helper_that_left_the_group_does_not_hold_it_up(monkeypatch):
    monkeypatch.setattr(processes, "GRACE", 0.2)
    leaves = "import os, time; os.fork() and os._exit(0); os.setsid(); time.sleep(8)"
    started = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        processes.run([sys.executable, "-c", leaves], 1, stdout=subprocess.PIPE)
    assert time.monotonic() - started < 4


def test_helpers_of_a_program_that_was_killed_end_too(tmp_path):
    killed = SLEEPER.replace("time.sleep(60)", "import os; os.kill(os.getpid(), 9)")
    with open(tmp_path / "out", "w+") as out:
        assert processes.run([sys.executable, "-c", killed], 10, stdout=out).returncode == -signal.SIGKILL
        out.seek(0)
        assert gone(int(out.read()))


PROGRAM = """
import signal, sys
sys.path.insert(0, sys.argv[1])
import processes
for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(number, signal.SIG_DFL)  # whoever runs the tests may have switched one off
processes.end_when_told()
try:
    print("ready", flush=True)
    processes.run([sys.executable, "-c", sys.argv[2]], 60)
finally:
    print("cleaned up", flush=True)
"""


@pytest.mark.parametrize("number", [signal.SIGTERM, signal.SIGINT, signal.SIGHUP])
def test_a_signal_ends_everything_in_order(number):
    from conftest import CODE

    program = subprocess.Popen([sys.executable, "-c", PROGRAM, str(CODE), SLEEPER], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    assert program.stdout.readline() == "ready\n"
    helper = int(program.stdout.readline())
    program.send_signal(number)
    assert program.communicate(timeout=5)[0] == "cleaned up\n" and gone(helper)


def test_nohup_keeps_working():
    before = {number: signal.getsignal(number) for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
    try:
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        processes.end_when_told()
        assert signal.getsignal(signal.SIGHUP) == signal.SIG_IGN and callable(signal.getsignal(signal.SIGTERM))
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)
