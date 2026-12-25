# hotdocs-criterion: sha256:7c8d1e58fa7b07884a4d82df269a395eac996702b63a5b307524ed30880ed5b9
import importlib.util
import os
import signal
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


def _is_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _read_pids(pid_file):
    if not pid_file.exists():
        return []
    pids = []
    for line in pid_file.read_text().splitlines():
        line = line.strip()
        if line.isdigit():
            pids.append(int(line))
    return pids


def test_no_process_a_run_started_outlives_score(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    pid_dir = tmp_path / "pids"
    pid_dir.mkdir()
    pid_file = pid_dir / "grandchild_pids.txt"

    child_code = (
        "import subprocess, sys\n"
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'], "
        "start_new_session=True, stdin=subprocess.DEVNULL, "
        "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
        "with open(" + repr(str(pid_file)) + ", 'a') as f:\n"
        "    f.write(str(p.pid) + chr(10))\n"
    )

    test_src = (
        "import subprocess\n"
        "import sys\n"
        "\n"
        "import qux\n"
        "\n"
        "\n"
        "def test_qux_with_orphaned_grandchild():\n"
        "    child = subprocess.Popen([sys.executable, '-c', " + repr(child_code) + "], "
        "start_new_session=True, stdin=subprocess.DEVNULL, "
        "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
        "    child.wait()\n"
        "    assert qux.qux() == 4\n"
    )
    test_file = tests_dir / "test_qux_orphan.py"
    test_file.write_text(test_src)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True
        try:
            result = mutation_scorer.score(
                "comp-qux", repo_root, [str(test_file.resolve())], environment
            )
            assert result is not None

            pids = _read_pids(pid_file)
            assert pids, "the test never started a grandchild (no pid written)"

            deadline = time.monotonic() + 5.0
            still_running = [pid for pid in pids if _is_running(pid)]
            while still_running and time.monotonic() < deadline:
                time.sleep(0.1)
                still_running = [pid for pid in pids if _is_running(pid)]
            assert still_running == [], (
                "processes started by a run outlived score: " + repr(still_running)
            )
        finally:
            for pid in _read_pids(pid_file):
                try:
                    os.kill(pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
    finally:
        environment.close()