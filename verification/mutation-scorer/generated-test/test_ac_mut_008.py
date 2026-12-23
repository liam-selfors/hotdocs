# hotdocs-criterion: sha256:10daad6c5b878da7934629c59351e9e2a82a7640dd8bccfd9acb1f996ce4cc2c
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
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    out = subprocess.run(
        ["ps", "-o", "stat=", "-p", str(pid)],
        capture_output=True,
        text=True,
    ).stdout.strip()
    if not out:
        return False
    return not out.startswith("Z")


def _write_fixture(repo_root, tests_dir, pid_file):
    comp_dir = repo_root / "specs" / "components" / "qux"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text(
        "def qux():\n"
        "    return 4\n"
    )

    grandchild_code = "import time; time.sleep(600)"
    child_code = (
        "import subprocess\n"
        "import sys\n"
        "p = subprocess.Popen([sys.executable, '-c', "
        + repr(grandchild_code)
        + "], start_new_session=True, stdin=subprocess.DEVNULL, "
        "stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
        "with open(sys.argv[1], 'a') as f:\n"
        "    f.write(str(p.pid) + '\\n')\n"
    )

    tests_dir.mkdir(parents=True)
    test_file = tests_dir / "test_qux_orphan.py"
    test_file.write_text(
        "import subprocess\n"
        "import sys\n"
        "\n"
        "import qux\n"
        "\n"
        "CHILD = " + repr(child_code) + "\n"
        "PIDFILE = " + repr(str(pid_file)) + "\n"
        "\n"
        "\n"
        "def test_qux_after_orphan():\n"
        "    child = subprocess.Popen(\n"
        "        [sys.executable, '-c', CHILD, PIDFILE],\n"
        "        start_new_session=True,\n"
        "        stdin=subprocess.DEVNULL,\n"
        "        stdout=subprocess.DEVNULL,\n"
        "        stderr=subprocess.DEVNULL,\n"
        "    )\n"
        "    child.wait(timeout=60)\n"
        "    assert qux.qux() == 4\n"
    )
    return test_file


def test_ac_mut_008_no_orphan_outlives_score(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    tests_dir = tmp_path / "tests"
    pid_file = tmp_path / "pids.txt"
    test_file = _write_fixture(repo_root, tests_dir, pid_file)

    run_environment = load_module(
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py",
        "run_environment",
    )
    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
        assert result is not None

        pids = _read_pids(pid_file)
        assert pids, "the test never ran: no grandchild pid was written"

        deadline = time.monotonic() + 5.0
        alive = [pid for pid in pids if _running(pid)]
        while alive and time.monotonic() < deadline:
            time.sleep(0.1)
            alive = [pid for pid in alive if _running(pid)]
        assert alive == [], "processes still running 5s after score returned: " + repr(alive)
    finally:
        for pid in _read_pids(pid_file):
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        environment.close()