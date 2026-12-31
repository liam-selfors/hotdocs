# hotdocs-criterion: sha256:b2f44579220a6220b004d500f53d30e8dbcf75731265d7f1dc74effcbd559e79
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import hotdocs_cli


pytestmark = pytest.mark.skipif(
    not (hasattr(signal, "SIGTERM") and hasattr(signal, "SIGHUP")),
    reason="needs SIGTERM and SIGHUP",
)


def _import_root():
    path = Path(hotdocs_cli.__file__).resolve()
    if path.name == "__init__.py":
        return str(path.parent.parent)
    return str(path.parent)


def _write_llm_endpoint(project):
    d = project / "gen" / "llm-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "def load_config(config_path=None):\n"
        "    return None\n"
    )
    (d / "llm_endpoint.py").write_text(src)


def _write_sleeping_component(project):
    d = project / "gen" / "provenance-tracker"
    d.mkdir(parents=True, exist_ok=True)
    log = str(project / "calls.log")
    state = str(project / "state.txt")
    src = (
        "import json\n"
        "import time\n"
        "LOG = " + repr(log) + "\n"
        "STATE = " + repr(state) + "\n"
        "def main(argv=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(argv) + '\\n')\n"
        "    with open(STATE, 'w') as f:\n"
        "        f.write('started')\n"
        "    try:\n"
        "        time.sleep(60)\n"
        "    finally:\n"
        "        with open(STATE, 'w') as f:\n"
        "            f.write('cleaned')\n"
        "    return 7\n"
    )
    (d / "provenance_tracker.py").write_text(src)


def _write_quick_component(project):
    d = project / "gen" / "provenance-tracker"
    d.mkdir(parents=True, exist_ok=True)
    log = str(project / "calls.log")
    src = (
        "import json\n"
        "LOG = " + repr(log) + "\n"
        "def main(argv=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(argv) + '\\n')\n"
        "    return 7\n"
    )
    (d / "provenance_tracker.py").write_text(src)


def _setup(tmp_path, sleeping=True):
    project = tmp_path / "project"
    project.mkdir()
    tool_root = tmp_path / "toolroot"
    tool_root.mkdir()
    _write_llm_endpoint(project)
    if sleeping:
        _write_sleeping_component(project)
    else:
        _write_quick_component(project)
    return project, tool_root


def _run_with_signal(tmp_path, signum, expected_code):
    project, tool_root = _setup(tmp_path, sleeping=True)
    script = (
        "import sys\n"
        "sys.path.insert(0, " + repr(_import_root()) + ")\n"
        "import hotdocs_cli\n"
        "sys.exit(hotdocs_cli.run(['verify'], tool_root="
        + repr(str(tool_root))
        + ", cwd="
        + repr(str(project))
        + "))\n"
    )
    script_path = tmp_path / "runner.py"
    script_path.write_text(script)
    env = dict(os.environ)
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = _import_root() + (os.pathsep + existing if existing else "")
    stderr_path = tmp_path / "runner.stderr"
    state = project / "state.txt"

    with open(stderr_path, "w") as err:
        proc = subprocess.Popen(
            [sys.executable, str(script_path)],
            cwd=str(project),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=err,
            start_new_session=True,
        )
        try:
            deadline = time.monotonic() + 30
            while True:
                if state.is_file() and state.read_text() == "started":
                    break
                if proc.poll() is not None:
                    pytest.fail(
                        "runner exited early with "
                        + repr(proc.returncode)
                        + ": "
                        + stderr_path.read_text()
                    )
                if time.monotonic() > deadline:
                    pytest.fail("runner never wrote 'started': " + stderr_path.read_text())
                time.sleep(0.05)

            os.kill(proc.pid, signum)
            try:
                code = proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pytest.fail("runner did not exit within 10 seconds of the signal")
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    pass
                proc.wait()

    assert code == expected_code, stderr_path.read_text()
    assert state.read_text() == "cleaned"


def test_sigterm_exits_143_after_cleanup(tmp_path):
    _run_with_signal(tmp_path, signal.SIGTERM, 128 + int(signal.SIGTERM))
    assert 128 + int(signal.SIGTERM) == 143


def test_sighup_exits_129_after_cleanup(tmp_path):
    _run_with_signal(tmp_path, signal.SIGHUP, 128 + int(signal.SIGHUP))
    assert 128 + int(signal.SIGHUP) == 129


def test_previous_sigterm_handler_restored(tmp_path):
    project, tool_root = _setup(tmp_path, sleeping=False)

    def recorder(signum, frame):
        pass

    original = signal.getsignal(signal.SIGTERM)
    signal.signal(signal.SIGTERM, recorder)
    try:
        result = hotdocs_cli.run(
            ["verify"],
            tool_root=str(tool_root),
            cwd=str(project),
            output_fn=lambda *a, **k: None,
        )
        assert result == 7
        assert signal.getsignal(signal.SIGTERM) is recorder
    finally:
        signal.signal(signal.SIGTERM, original)

    log = (project / "calls.log").read_text().splitlines()
    assert len(log) == 1