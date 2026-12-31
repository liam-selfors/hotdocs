# hotdocs-criterion: sha256:224d9f8735e3831598daa9b95b8e1c39aa28f194578978b6ad5ade936794a20d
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


def _is_running(pid):
    if pid <= 1:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    except OSError:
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
    if out.startswith("Z"):
        return False
    return True


def _read_pids(pid_file):
    pids = []
    if not pid_file.exists():
        return pids
    for line in pid_file.read_text().splitlines():
        line = line.strip()
        if line.isdigit():
            pids.append(int(line))
    return pids


def _write_fixture(repo_root):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def qux():\n    return 4\n")


CHILD_CODE = (
    "import subprocess\n"
    "import sys\n"
    "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'], start_new_session=True)\n"
    "with open(sys.argv[1], 'a') as f:\n"
    "    f.write(str(p.pid) + '\\n')\n"
)


def _test_source(pid_file):
    return (
        "import subprocess\n"
        "import sys\n"
        "\n"
        "import qux\n"
        "\n"
        "PID_FILE = " + repr(str(pid_file)) + "\n"
        "CHILD_CODE = " + repr(CHILD_CODE) + "\n"
        "\n"
        "\n"
        "def test_qux_returns_four():\n"
        "    child = subprocess.Popen([sys.executable, '-c', CHILD_CODE, PID_FILE], start_new_session=True)\n"
        "    child.wait()\n"
        "    assert qux.qux() == 4\n"
    )


def test_ac_mut_008_no_marked_process_outlives_score(tmp_path, monkeypatch):
    # The caller contains the run: no box prefix, so the grandchild's pid is a
    # real host pid and its write to the pid file is not refused. Only the
    # run's mark can then find the re-parented grandchild.
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    pid_file = tmp_path / "pids" / "grandchildren.txt"
    pid_file.parent.mkdir()
    test_file = tests_dir / "test_qux_spawn.py"
    test_file.write_text(_test_source(pid_file))

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")
    environment = run_environment.prepare("comp-qux", repo_root)
    assert field(environment, "ok") is True

    try:
        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
        assert result is not None

        pids = _read_pids(pid_file)
        assert pids, "the test never ran: no grandchild pid was written"

        deadline = time.monotonic() + 5.0
        running = [p for p in pids if _is_running(p)]
        while running and time.monotonic() < deadline:
            time.sleep(0.1)
            running = [p for p in running if _is_running(p)]
        assert running == [], (
            "processes still running 5 seconds after score returned: "
            + repr(running)
        )
    finally:
        for pid in _read_pids(pid_file):
            if pid > 1:
                try:
                    os.kill(pid, signal.SIGKILL)
                except Exception:
                    pass
        environment.close()