"""Programs that this tool starts must not outlive it, nor hold it up."""

import signal
import subprocess
import sys
import threading
import time

import pytest

from projects import processes
from testing.processes import SLEEPER, gone


@pytest.fixture(autouse=True)
def not_stopping():
    yield
    processes._stopping.clear()


def test_the_result_is_that_of_subprocess_run():
    done = processes.run(
        [sys.executable, "-c", "print('hello'); raise SystemExit(3)"], 10, stdout=subprocess.PIPE, text=True
    )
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
        thread = threading.Thread(
            target=lambda: outcomes.append(processes.run([sys.executable, "-c", SLEEPER], 60, stdout=out))
        )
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
