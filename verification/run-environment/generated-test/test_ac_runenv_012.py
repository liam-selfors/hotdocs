# hotdocs-criterion: sha256:3b2a2d5dd275f8f92c5593ed765486a3b3eb048e7d4b178352ecf74128b16ecb
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import run_environment


SLEEP_CODE = "import time; time.sleep(120)"

PARENT_CODE = (
    "import os, subprocess, sys, time\n"
    "b = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'], start_new_session=True)\n"
    "path = sys.argv[1]\n"
    "tmp = path + '.tmp'\n"
    "with open(tmp, 'w') as fh:\n"
    "    fh.write(str(b.pid))\n"
    "os.replace(tmp, path)\n"
    "time.sleep(120)\n"
)


def _state_from_proc(pid):
    stat = Path("/proc") / str(pid) / "stat"
    try:
        text = stat.read_text()
    except OSError:
        return None
    try:
        rest = text[text.rindex(")") + 2:]
        return rest.split()[0]
    except (ValueError, IndexError):
        return None


def _state_from_ps(pid):
    try:
        out = subprocess.run(
            ["/bin/ps", "-o", "stat=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    text = out.stdout.strip()
    return text or None


def pid_running(pid):
    """True when pid exists and is not a zombie."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    except OSError:
        return False
    state = _state_from_proc(pid)
    if state is None:
        state = _state_from_ps(pid)
    if state is not None and state.startswith("Z"):
        return False
    return True


def popen_running(proc):
    return proc.poll() is None


def wait_until(predicate, timeout):
    deadline = time.monotonic() + timeout
    while True:
        if predicate():
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)


@pytest.fixture
def procs():
    started = []
    pids = []

    class Tracker:
        def popen(self, args, **kwargs):
            proc = subprocess.Popen(
                args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                **kwargs
            )
            started.append(proc)
            return proc

        def track_pid(self, pid):
            pids.append(pid)

    yield Tracker()

    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    for proc in started:
        if proc.poll() is None:
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=10)
        except Exception:
            pass


def env_with_runs(value):
    env = dict(os.environ)
    if value is None:
        env.pop("HOTDOCS_RUNS", None)
    else:
        env["HOTDOCS_RUNS"] = value
    return env


def test_kill_tree_kills_descendants_in_new_session_but_not_unrelated(procs, tmp_path):
    pid_file = tmp_path / "b.pid"
    a = procs.popen([sys.executable, "-c", PARENT_CODE, str(pid_file)])
    c = procs.popen([sys.executable, "-c", SLEEP_CODE])

    assert wait_until(pid_file.is_file, 15), "grandchild B never wrote its pid"
    b_pid = int(pid_file.read_text().strip())
    procs.track_pid(b_pid)

    assert popen_running(a)
    assert pid_running(b_pid)
    assert popen_running(c)

    run_environment.kill_tree(a.pid)

    assert wait_until(lambda: not popen_running(a) and not pid_running(b_pid), 5), (
        "A or B still running after kill_tree"
    )
    assert popen_running(c), "unrelated child C was killed"


def test_end_marked_kills_only_processes_holding_token(procs):
    d = procs.popen(
        [sys.executable, "-c", SLEEP_CODE],
        env=env_with_runs("1111:2222"),
        start_new_session=True,
    )
    e = procs.popen(
        [sys.executable, "-c", SLEEP_CODE],
        env=env_with_runs("3333"),
        start_new_session=True,
    )
    f = procs.popen(
        [sys.executable, "-c", SLEEP_CODE],
        env=env_with_runs(None),
        start_new_session=True,
    )
    time.sleep(0.3)
    assert popen_running(d) and popen_running(e) and popen_running(f)

    run_environment.end_marked("2222", 0)

    assert wait_until(lambda: not popen_running(d), 5), "D still running after end_marked"
    assert popen_running(e), "E was killed"
    assert popen_running(f), "F was killed"


def test_end_marked_spares_run_pid(procs):
    g = procs.popen(
        [sys.executable, "-c", SLEEP_CODE],
        env=env_with_runs("4444"),
        start_new_session=True,
    )
    time.sleep(0.3)
    assert popen_running(g)

    run_environment.end_marked("4444", g.pid)

    time.sleep(1.0)
    assert popen_running(g), "G (the run_pid) was killed"


def test_no_listing_possible_neither_raises(monkeypatch, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    monkeypatch.setattr(sys, "platform", "plan9")

    run_environment.kill_tree(999999)
    run_environment.end_marked("x", 0)