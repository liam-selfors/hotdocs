# hotdocs-criterion: sha256:039e1c128a9a5f4c67db152c7469a61a1eb788f279cd907dc60e788b9c9c46f9
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import hotdocs_cli


COMPONENT_DIR = ("gen", "provenance-tracker")
COMPONENT_FILE = "provenance_tracker.py"


def write_file(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def fake_llm_endpoint_source():
    return (
        "def load_config(config_path=None):\n"
        "    return None\n"
    )


def sleeping_component_source(project):
    log_path = str(Path(project) / "calls.log")
    state_path = str(Path(project) / "state.txt")
    return (
        "import json\n"
        "import time\n"
        "\n"
        "LOG = " + repr(log_path) + "\n"
        "STATE = " + repr(state_path) + "\n"
        "\n"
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
        "    return 0\n"
    )


def quick_component_source(project):
    log_path = str(Path(project) / "calls.log")
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(log_path) + "\n"
        "\n"
        "def main(argv=None):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps(argv) + '\\n')\n"
        "    return 7\n"
    )


def build_fixture(tmp_path, component_source_fn):
    project = tmp_path / "project"
    tool_root = tmp_path / "tool"
    project.mkdir()
    tool_root.mkdir()
    for root in (project, tool_root):
        write_file(
            root.joinpath(*COMPONENT_DIR) / COMPONENT_FILE,
            component_source_fn(project),
        )
        write_file(
            root / "gen" / "llm-endpoint" / "llm_endpoint.py",
            fake_llm_endpoint_source(),
        )
    return project, tool_root


def runner_source(project, tool_root):
    return (
        "import sys\n"
        "sys.path[:0] = " + repr(list(sys.path)) + "\n"
        "import hotdocs_cli\n"
        "sys.exit(hotdocs_cli.run(['verify'], tool_root="
        + repr(str(tool_root))
        + ", cwd="
        + repr(str(project))
        + "))\n"
    )


def read_state(project):
    path = Path(project) / "state.txt"
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def run_and_signal(tmp_path, signum):
    project, tool_root = build_fixture(tmp_path, sleeping_component_source)
    script = tmp_path / "runner.py"
    write_file(script, runner_source(project, tool_root))
    stderr_path = tmp_path / "runner.stderr"
    stderr_file = open(stderr_path, "wb")
    proc = subprocess.Popen(
        [sys.executable, str(script)],
        cwd=str(project),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=stderr_file,
        start_new_session=True,
    )
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if read_state(project) == "started":
                break
            if proc.poll() is not None:
                break
            time.sleep(0.05)
        stderr_file.flush()
        assert read_state(project) == "started", (
            "runner never reached 'started'; rc="
            + repr(proc.poll())
            + " stderr="
            + repr(stderr_path.read_text(errors="replace"))
        )
        # Give the runner a moment to be inside the sleep.
        time.sleep(0.2)
        proc.send_signal(signum)
        try:
            rc = proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pytest.fail("runner did not exit within 10 seconds of the signal")
        return rc, read_state(project), stderr_path
    finally:
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                proc.kill()
            proc.wait()
        stderr_file.close()


@pytest.mark.skipif(not hasattr(signal, "SIGTERM"), reason="no SIGTERM")
def test_sigterm_exits_143_and_finally_runs(tmp_path):
    rc, state, stderr_path = run_and_signal(tmp_path, signal.SIGTERM)
    assert rc == 128 + signal.SIGTERM == 143, (
        "rc=" + repr(rc) + " stderr=" + repr(stderr_path.read_text(errors="replace"))
    )
    assert state == "cleaned"


@pytest.mark.skipif(not hasattr(signal, "SIGHUP"), reason="no SIGHUP")
def test_sighup_exits_129_and_finally_runs(tmp_path):
    rc, state, stderr_path = run_and_signal(tmp_path, signal.SIGHUP)
    assert rc == 128 + signal.SIGHUP == 129, (
        "rc=" + repr(rc) + " stderr=" + repr(stderr_path.read_text(errors="replace"))
    )
    assert state == "cleaned"


@pytest.mark.skipif(not hasattr(signal, "SIGTERM"), reason="no SIGTERM")
def test_previous_sigterm_handler_is_restored(tmp_path):
    import threading

    assert threading.current_thread() is threading.main_thread()
    project, tool_root = build_fixture(tmp_path, quick_component_source)

    def recorder(signum, frame):
        recorder.calls.append(signum)

    recorder.calls = []

    original_term = signal.getsignal(signal.SIGTERM)
    has_hup = hasattr(signal, "SIGHUP")
    original_hup = signal.getsignal(signal.SIGHUP) if has_hup else None
    signal.signal(signal.SIGTERM, recorder)
    try:
        result = hotdocs_cli.run(["verify"], tool_root=str(tool_root), cwd=str(project))
        assert result == 7
        log = (project / "calls.log").read_text(encoding="utf-8")
        assert len(log.splitlines()) == 1
        assert signal.getsignal(signal.SIGTERM) is recorder
    finally:
        signal.signal(signal.SIGTERM, original_term)
        if has_hup and original_hup is not None:
            signal.signal(signal.SIGHUP, original_hup)