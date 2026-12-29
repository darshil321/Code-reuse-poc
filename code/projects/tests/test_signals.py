"""What happens when somebody ends this tool."""

import signal
import subprocess
import sys

import pytest

from projects import processes
from testing.place import CODE
from testing.processes import SLEEPER, gone

PROGRAM = """
import signal, sys
sys.path.insert(0, sys.argv[1])
from projects import processes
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
    program = subprocess.Popen(
        [sys.executable, "-c", PROGRAM, str(CODE), SLEEPER],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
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
