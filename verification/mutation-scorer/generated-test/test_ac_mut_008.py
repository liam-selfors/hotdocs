# hotdocs-criterion: sha256:d84d890724f2c7f826bde14d6f3230894f41de7d4033b2b1d485a49dbebcc3b1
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


def _is_zombie(pid):
    stat_path = Path("/proc/" + str(pid) + "/stat")
    if stat_path.exists():
        try:
            text = stat_path.read_text()
            after = text.rsplit(")", 1)[1].split()
            return bool(after) and after[0] == "Z"
        except Exception:
            return False
    ps = "/bin/ps" if os.path.exists("/bin/ps") else "ps"
    try:
        out = subprocess.run(
            [ps, "-o", "stat=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    except Exception:
        return False
    if not out:
        return True  # ps does not list it: treat as gone
    return out.startswith("Z")


def _is_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return not _is_zombie(pid)


def _read_pids(pid_file):
    if not pid_file.exists():
        return []
    pids = []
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
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/qux/\n"
        "---\n"
        "\n"
        "# Qux\n"
    )
    code_dir = repo_root / "gen" / "qux"
    code_dir.mkdir(parents=True)
    (code_dir / "qux.py").write_text("def qux():\n    return 4\n")


def test_ac_mut_008_no_orphaned_grandchild_outlives_score(tmp_path, monkeypatch):
    # The caller "contains" the run, so no box prefix (and no write denial
    # or pid namespace) applies; ending marked runs must still happen.
    monkeypatch.setenv("HOTDOCS_CONTAINED", "1")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    pid_file = tmp_path / "grandchild_pids.txt"

    child_code = (
        "import subprocess, sys\n"
        "g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'],"
        " start_new_session=True, stdin=subprocess.DEVNULL,"
        " stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
        "f = open(sys.argv[1], 'a')\n"
        "f.write(str(g.pid) + chr(10))\n"
        "f.close()\n"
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
    test_file = tests_dir / "test_qux_grandchild.py"
    test_file.write_text(test_source)

    run_env_path = (
        Path(mutation_scorer.__file__).resolve().parents[1]
        / "run-environment"
        / "run_environment.py"
    )
    run_environment = load_module(run_env_path, "run_environment")

    environment = run_environment.prepare("comp-qux", repo_root)
    try:
        assert field(environment, "ok") is True, field(environment, "failure_message")

        result = mutation_scorer.score(
            "comp-qux", repo_root, [str(test_file.resolve())], environment
        )
        returned_at = time.monotonic()
        assert result is not None

        pids = _read_pids(pid_file)
        assert pids, (
            "the test never wrote a grandchild pid; mutation_error="
            + repr(field(result, "mutation_error"))
        )

        deadline = returned_at + 5.0
        alive = [p for p in pids if _is_running(p)]
        while alive and time.monotonic() < deadline:
            time.sleep(0.1)
            alive = [p for p in alive if _is_running(p)]
        assert alive == [], (
            "processes still running 5 seconds after score returned: " + repr(alive)
        )
    finally:
        for pid in _read_pids(pid_file):
            try:
                os.kill(pid, signal.SIGKILL)
            except Exception:
                pass
        try:
            environment.close()
        except Exception:
            pass