# hotdocs-criterion: sha256:d73c0f7e16b902bb10707d2c5ca41014ea9b2dfbdd39bf8a5d2af52e4da17ec0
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


def _running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    try:
        r = subprocess.run(
            ["ps", "-o", "stat=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception:
        return True
    stat = r.stdout.strip()
    if not stat:
        return False
    return not stat.startswith("Z")


def _read_pids(pid_file):
    if not pid_file.is_file():
        return []
    pids = []
    for line in pid_file.read_text().splitlines():
        line = line.strip()
        if line.isdigit():
            pids.append(int(line))
    return pids


def test_ac_mut_008_no_marked_process_outlives_score(tmp_path):
    repo_root = tmp_path / "repo"
    tests_dir = tmp_path / "tests"
    pid_file = tmp_path / "grandchild_pids.txt"
    repo_root.mkdir()
    tests_dir.mkdir()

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
    _write(
        repo_root / "gen" / "qux" / "qux.py",
        "def qux():\n"
        "    return 4\n",
    )

    child_code = "\n".join(
        [
            "import subprocess",
            "import sys",
            "p = subprocess.Popen(",
            "    [sys.executable, '-c', 'import time; time.sleep(600)'],",
            "    start_new_session=True,",
            "    stdin=subprocess.DEVNULL,",
            "    stdout=subprocess.DEVNULL,",
            "    stderr=subprocess.DEVNULL,",
            ")",
            "with open(sys.argv[1], 'a') as f:",
            "    f.write(str(p.pid) + '\\n')",
            "",
        ]
    )

    test_source = (
        "import subprocess\n"
        "import sys\n"
        "\n"
        "import qux\n"
        "\n"
        "PID_FILE = " + repr(str(pid_file)) + "\n"
        "CHILD = " + repr(child_code) + "\n"
        "\n"
        "\n"
        "def test_qux():\n"
        "    child = subprocess.Popen(\n"
        "        [sys.executable, '-c', CHILD, PID_FILE],\n"
        "        start_new_session=True,\n"
        "        stdin=subprocess.DEVNULL,\n"
        "        stdout=subprocess.DEVNULL,\n"
        "        stderr=subprocess.DEVNULL,\n"
        "    )\n"
        "    child.wait()\n"
        "    assert qux.qux() == 4\n"
    )
    test_file = tests_dir / "test_qux_spawns.py"
    _write(test_file, test_source)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
        assert result is not None

        pids = _read_pids(pid_file)
        assert pids, "the test's child never wrote a grandchild pid; the test did not run"

        deadline = time.monotonic() + 5.0
        alive = [p for p in pids if _running(p)]
        while alive and time.monotonic() < deadline:
            time.sleep(0.1)
            alive = [p for p in alive if _running(p)]
        assert alive == [], "grandchild processes still running after score: " + repr(alive)
    finally:
        for pid in _read_pids(pid_file):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        environment.close()