# hotdocs-criterion: sha256:82a589e13a153dfc7f5430a90e6538798afa60df6bdc38912b97426827283fc2
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import mutation_scorer


QUX_SOURCE = "def n():\n    return 1 + 1\n"

TEST_SOURCE = (
    "import os\n"
    "import time\n"
    "\n"
    "import qux\n"
    "\n"
    "\n"
    "def test_wait():\n"
    "    if qux.n() == 2:\n"
    "        time.sleep(3)\n"
    "    else:\n"
    "        with open(os.environ['QUX_PID_FILE'], 'w') as handle:\n"
    "            handle.write(str(os.getpid()))\n"
    "        time.sleep(600)\n"
)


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
    (code_dir / "qux.py").write_text(QUX_SOURCE)


def _runner_source(scorer_dir, repo_root, test_path, marker_path):
    return (
        "import importlib.util\n"
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "sys.path.insert(0, " + repr(str(scorer_dir)) + ")\n"
        "import mutation_scorer\n"
        "\n"
        "\n"
        "def load_module(path, module_name):\n"
        "    spec = importlib.util.spec_from_file_location(module_name, path)\n"
        "    module = importlib.util.module_from_spec(spec)\n"
        "    sys.modules[module_name] = module\n"
        "    spec.loader.exec_module(module)\n"
        "    return module\n"
        "\n"
        "\n"
        "def field(value, name):\n"
        "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
        "\n"
        "\n"
        "run_environment = load_module(\n"
        "    Path(mutation_scorer.__file__).resolve().parents[1]\n"
        "    / 'run-environment' / 'run_environment.py',\n"
        "    'run_environment',\n"
        ")\n"
        "repo_root = Path(" + repr(str(repo_root)) + ")\n"
        "env = run_environment.prepare('comp-qux', repo_root)\n"
        "try:\n"
        "    with open(" + repr(str(marker_path)) + ", 'w') as handle:\n"
        "        handle.write('prepared ok=' + repr(field(env, 'ok')) + '\\n')\n"
        "    if not field(env, 'ok'):\n"
        "        print('prepare failed:', field(env, 'failure_message'), flush=True)\n"
        "        sys.exit(3)\n"
        "    mutation_scorer.score(\n"
        "        'comp-qux', repo_root, [" + repr(str(test_path)) + "], env\n"
        "    )\n"
        "finally:\n"
        "    env.close()\n"
    )


def _is_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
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


def _read_pid(pid_file):
    try:
        text = pid_file.read_text().strip()
    except OSError:
        return None
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def test_ac_mut_026(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _write_fixture(repo_root)

    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    test_path = tests_dir / "test_wait.py"
    test_path.write_text(TEST_SOURCE)

    outside = tmp_path / "outside"
    outside.mkdir()
    pid_file = outside / "qux.pid"
    marker_path = outside / "runner.marker"
    log_path = outside / "runner.log"

    runner_dir = tmp_path / "runner"
    runner_dir.mkdir()
    runner_path = runner_dir / "runner.py"
    scorer_dir = Path(mutation_scorer.__file__).resolve().parent
    runner_path.write_text(
        _runner_source(scorer_dir, repo_root.resolve(), test_path.resolve(), marker_path)
    )

    env = dict(os.environ)
    env["HOTDOCS_CONTAINED"] = "1"
    env["HOTDOCS_MUTATION_JOBS"] = "2"
    env["QUX_PID_FILE"] = str(pid_file)

    log_handle = open(log_path, "w")
    proc = subprocess.Popen(
        [sys.executable, str(runner_path)],
        cwd=str(tmp_path),
        env=env,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    mutant_pid = None
    try:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            mutant_pid = _read_pid(pid_file)
            if mutant_pid is not None:
                break
            if proc.poll() is not None:
                break
            time.sleep(0.2)

        if mutant_pid is None:
            log_handle.flush()
            output = log_path.read_text() if log_path.exists() else ""
            marker = marker_path.read_text() if marker_path.exists() else "(no marker)"
            raise AssertionError(
                "pid file did not appear within 120 seconds; runner exit "
                + repr(proc.poll())
                + "; marker: "
                + marker
                + "\noutput:\n"
                + output[-4000:]
            )

        assert _is_running(mutant_pid), "the mutant's test process was not running when found"

        os.kill(proc.pid, signal.SIGINT)
        signalled_at = time.monotonic()

        try:
            proc.wait(timeout=max(0.1, signalled_at + 15 - time.monotonic()))
        except subprocess.TimeoutExpired:
            raise AssertionError("runner did not exit within 15 seconds of SIGINT")

        while time.monotonic() < signalled_at + 15:
            if not _is_running(mutant_pid):
                break
            time.sleep(0.2)
        assert not _is_running(mutant_pid), (
            "process " + repr(mutant_pid) + " still running 15 seconds after SIGINT"
        )
    finally:
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            try:
                proc.kill()
            except OSError:
                pass
            try:
                proc.wait(timeout=10)
            except Exception:
                pass
        leftover = mutant_pid if mutant_pid is not None else _read_pid(pid_file)
        if leftover is not None and leftover > 1:
            try:
                if _is_running(leftover):
                    os.kill(leftover, signal.SIGKILL)
            except OSError:
                pass
        log_handle.close()