# hotdocs-criterion: sha256:9b155ddf27674cdbf43da178e49de549a36a5733e05cf6f5d2c7344a4891eded
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import run_environment


SLEEP_CODE = "import time; time.sleep(120)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def child_env(runs=None):
    env = dict(os.environ)
    env.pop("HOTDOCS_RUNS", None)
    if runs is not None:
        env["HOTDOCS_RUNS"] = runs
    return env


def alive(pid):
    """True while pid exists and is not a zombie."""
    if pid <= 1:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    stat = ""
    proc_stat = Path("/proc") / str(pid) / "stat"
    try:
        if proc_stat.exists():
            stat = proc_stat.read_text().rsplit(")", 1)[1].split()[0]
        elif os.path.exists("/bin/ps"):
            stat = subprocess.run(
                ["/bin/ps", "-o", "stat=", "-p", str(pid)],
                capture_output=True,
                text=True,
                timeout=10,
            ).stdout.strip()
    except Exception:
        stat = ""
    return not stat.startswith("Z")


def wait_until(cond, timeout=5.0, step=0.05):
    deadline = time.monotonic() + timeout
    while True:
        if cond():
            return True
        if time.monotonic() >= deadline:
            return cond()
        time.sleep(step)


@pytest.fixture
def procs():
    started = []
    extra_pids = []
    yield started, extra_pids
    for pid in extra_pids:
        if pid > 1:
            try:
                os.kill(pid, signal.SIGKILL)
            except Exception:
                pass
    for p in started:
        try:
            if p.poll() is None:
                p.kill()
        except Exception:
            pass
        try:
            p.wait(timeout=10)
        except Exception:
            pass


def test_kill_tree_ends_child_and_detached_grandchild_not_unrelated(tmp_path, procs):
    started, extra_pids = procs
    pid_file = tmp_path / "b.pid"
    tmp_file = tmp_path / "b.pid.tmp"
    code = (
        "import os, subprocess, sys, time\n"
        "p = subprocess.Popen([sys.executable, '-c', " + repr(SLEEP_CODE) + "], start_new_session=True)\n"
        "with open(" + repr(str(tmp_file)) + ", 'w') as f:\n"
        "    f.write(str(p.pid))\n"
        "os.replace(" + repr(str(tmp_file)) + ", " + repr(str(pid_file)) + ")\n"
        "time.sleep(120)\n"
    )
    a = subprocess.Popen([sys.executable, "-c", code], env=child_env())
    started.append(a)
    c = subprocess.Popen([sys.executable, "-c", SLEEP_CODE], env=child_env())
    started.append(c)

    assert wait_until(pid_file.exists, timeout=20), "grandchild B never started"
    b_pid = int(pid_file.read_text().strip())
    extra_pids.append(b_pid)
    assert b_pid > 1
    assert alive(b_pid)
    assert a.poll() is None

    run_environment.kill_tree(a.pid)

    assert wait_until(lambda: a.poll() is not None, timeout=5), "A still running"
    assert wait_until(lambda: not alive(b_pid), timeout=5), "B still running"
    assert c.poll() is None, "C was killed"


def test_end_marked_ends_only_processes_holding_token(procs):
    started, _ = procs
    d = subprocess.Popen(
        [sys.executable, "-c", SLEEP_CODE],
        env=child_env("1111:2222"),
        start_new_session=True,
    )
    started.append(d)
    e = subprocess.Popen(
        [sys.executable, "-c", SLEEP_CODE],
        env=child_env("3333"),
        start_new_session=True,
    )
    started.append(e)
    f = subprocess.Popen(
        [sys.executable, "-c", SLEEP_CODE],
        env=child_env(None),
        start_new_session=True,
    )
    started.append(f)
    time.sleep(0.5)
    assert d.poll() is None and e.poll() is None and f.poll() is None

    run_environment.end_marked("2222", 0)

    assert wait_until(lambda: d.poll() is not None, timeout=5), "D still running"
    assert e.poll() is None, "E was killed"
    assert f.poll() is None, "F was killed"


def test_end_marked_spares_run_pid(procs):
    started, _ = procs
    g = subprocess.Popen(
        [sys.executable, "-c", SLEEP_CODE],
        env=child_env("4444"),
        start_new_session=True,
    )
    started.append(g)
    time.sleep(0.5)
    assert g.poll() is None

    run_environment.end_marked("4444", g.pid)

    time.sleep(1.0)
    assert g.poll() is None, "G (the run_pid) was killed"


def test_neither_raises_without_process_listing(tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    monkeypatch.setattr(sys, "platform", "plan9")

    assert run_environment.kill_tree(999999) is None
    assert run_environment.end_marked("x", 0) is None