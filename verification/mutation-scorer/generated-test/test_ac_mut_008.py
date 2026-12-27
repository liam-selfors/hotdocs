# hotdocs-criterion: sha256:98131535c47fd1eee6c4fe66a4d2f1742d8caeb34494c9c912b3bf1fc8b6a04a
import importlib.util
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import mutation_scorer


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _build_fixture(tmp_path):
    repo_root = tmp_path / "repo"
    _write(
        repo_root / "specs" / "components" / "qux" / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n",
    )
    _write(repo_root / "gen" / "qux" / "qux.py", "def qux():\n    return 4\n")
    return repo_root


def _build_test_file(tmp_path, pid_file):
    child_src = (
        "import subprocess\n"
        "import sys\n"
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'], start_new_session=True)\n"
        "with open(" + repr(str(pid_file)) + ", 'a') as f:\n"
        "    f.write(str(p.pid) + '\\n')\n"
    )
    test_src = (
        "import subprocess\n"
        "import sys\n"
        "\n"
        "import qux\n"
        "\n"
        "CHILD = " + repr(child_src) + "\n"
        "\n"
        "\n"
        "def test_qux_after_orphaned_grandchild():\n"
        "    child = subprocess.Popen([sys.executable, '-c', CHILD], start_new_session=True)\n"
        "    child.wait(timeout=60)\n"
        "    assert qux.qux() == 4\n"
    )
    test_path = tmp_path / "tests" / "test_qux_orphan.py"
    _write(test_path, test_src)
    return test_path


def _read_pids(pid_file):
    if not pid_file.exists():
        return []
    pids = []
    for line in pid_file.read_text().splitlines():
        line = line.strip()
        if line.isdigit():
            pids.append(int(line))
    return pids


def _running(pid):
    # Reap it if it happens to be our own child, so a zombie is not counted.
    try:
        os.waitpid(pid, os.WNOHANG)
    except (ChildProcessError, OSError):
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    except OSError:
        return False
    stat = Path("/proc") / str(pid) / "stat"
    if stat.parent.is_dir():
        try:
            text = stat.read_text()
            state = text[text.rindex(")") + 1 :].split()[0]
            return state not in ("Z", "X")
        except (OSError, ValueError, IndexError):
            return False
    try:
        out = subprocess.run(
            ["/bin/ps", "-o", "stat=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except Exception:
        return True
    if not out:
        return False
    return not out.startswith("Z")


def test_ac_mut_008_no_grandchild_outlives_score(tmp_path, monkeypatch):
    # The write rule of a sandbox-exec box would stop the test writing its
    # pid file outside the job's sandbox; this criterion is about ending
    # marked runs, so the runs are treated as contained by the caller.
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")

    repo_root = _build_fixture(tmp_path)
    pid_file = tmp_path / "pids" / "grandchildren.txt"
    pid_file.parent.mkdir(parents=True, exist_ok=True)
    test_path = _build_test_file(tmp_path, pid_file)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")
    environment = run_environment.prepare("comp-qux", repo_root)
    pids = []
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_path)], environment
        )
        returned_at = time.monotonic()

        pids = _read_pids(pid_file)
        assert pids, (
            "the test never recorded a grandchild pid; mutation_error="
            + repr(field(result, "mutation_error"))
            + " faulty_output="
            + repr(field(result, "faulty_output"))
        )

        deadline = returned_at + 5.0
        alive = [p for p in pids if _running(p)]
        while alive and time.monotonic() < deadline:
            time.sleep(0.1)
            alive = [p for p in alive if _running(p)]
        assert alive == [], (
            "processes written to the pid file still running 5 seconds after score returned: "
            + repr(alive)
        )
    finally:
        for p in pids or _read_pids(pid_file):
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
        environment.close()