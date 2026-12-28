# hotdocs-criterion: sha256:c372e28b283bf45c4746e7334c7d0a75dccfc61f9f2009f5515daf73b331db27
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import run_environment


SLEEP_CODE = "import time; time.sleep(120)"


def _ps_path():
    for candidate in ("/bin/ps", "/usr/bin/ps"):
        if os.path.exists(candidate):
            return candidate
    return None


def pid_alive(pid):
    """True when pid names a running, non-zombie process."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    ps = _ps_path()
    if ps is None:
        return True
    try:
        out = subprocess.run(
            [ps, "-o", "stat=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except Exception:
        return True
    if not out:
        return False
    return not out.startswith("Z")


def proc_alive(proc):
    return proc.poll() is None


def wait_until(predicate, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.05)
    return predicate()


@pytest.fixture
def tracker():
    procs = []
    pids = []
    yield procs, pids
    for proc in procs:
        if proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except Exception:
            pass


def child_env(runs):
    env = dict(os.environ)
    env.pop("HOTDOCS_RUNS", None)
    if runs is not None:
        env["HOTDOCS_RUNS"] = runs
    return env


def start_sleeper(procs, runs=None, new_session=False, env_given=False):
    kwargs = {}
    if env_given:
        kwargs["env"] = child_env(runs)
    proc = subprocess.Popen(
        [sys.executable, "-c", SLEEP_CODE],
        start_new_session=new_session,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **kwargs
    )
    procs.append(proc)
    return proc


def test_kill_tree_ends_child_and_detached_grandchild_only(tmp_path, tracker):
    procs, pids = tracker
    pid_file = tmp_path / "b.pid"
    tmp_pid_file = tmp_path / "b.pid.tmp"
    script = (
        "import os, subprocess, sys, time\n"
        "b = subprocess.Popen([sys.executable, '-c', " + repr(SLEEP_CODE) + "],"
        " start_new_session=True)\n"
        "with open(" + repr(str(tmp_pid_file)) + ", 'w') as f:\n"
        "    f.write(str(b.pid))\n"
        "os.replace(" + repr(str(tmp_pid_file)) + ", " + repr(str(pid_file)) + ")\n"
        "time.sleep(120)\n"
    )
    script_path = tmp_path / "child_a.py"
    script_path.write_text(script)

    a = subprocess.Popen(
        [sys.executable, str(script_path)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    procs.append(a)
    c = start_sleeper(procs)

    assert wait_until(lambda: pid_file.is_file(), 15), "A never wrote B's pid"
    b_pid = int(pid_file.read_text().strip())
    pids.append(b_pid)
    assert pid_alive(b_pid)
    assert proc_alive(a)
    assert proc_alive(c)

    run_environment.kill_tree(a.pid)

    gone = wait_until(lambda: not proc_alive(a) and not pid_alive(b_pid), 5)
    assert not proc_alive(a), "A is still running"
    assert not pid_alive(b_pid), "B is still running"
    assert gone
    assert proc_alive(c), "C was killed"


def test_end_marked_ends_only_processes_holding_the_token(tracker):
    procs, pids = tracker
    d = start_sleeper(procs, runs="1111:2222", new_session=True, env_given=True)
    e = start_sleeper(procs, runs="3333", new_session=True, env_given=True)
    f = start_sleeper(procs, runs=None, new_session=True, env_given=True)
    time.sleep(0.5)
    assert proc_alive(d) and proc_alive(e) and proc_alive(f)

    run_environment.end_marked("2222", 0)

    wait_until(lambda: not proc_alive(d), 5)
    assert not proc_alive(d), "D is still running"
    assert proc_alive(e), "E was killed"
    assert proc_alive(f), "F was killed"


def test_end_marked_spares_the_run_pid(tracker):
    procs, pids = tracker
    g = start_sleeper(procs, runs="4444", new_session=True, env_given=True)
    time.sleep(0.5)
    assert proc_alive(g)

    run_environment.end_marked("4444", g.pid)

    time.sleep(1.0)
    assert proc_alive(g), "G was killed though it is the run's own pid"


def test_neither_raises_without_process_listing(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    monkeypatch.setattr(sys, "platform", "plan9")

    run_environment.kill_tree(999999)
    run_environment.end_marked("x", 0)