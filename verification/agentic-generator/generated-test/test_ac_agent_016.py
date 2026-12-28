# hotdocs-criterion: sha256:0afc5b5cc5af61637978c2541b8a5e6df2c7a113487ce35a7310ab1e336a7799
"""AC-AGENT-016 (R-AGENT-013): every command check_import runs on the host
is started in a session of its own, and its cleanup runs in a finally
around the wait, so KeyboardInterrupt ends it before propagating."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import agentic_generator


MODDIR = os.path.dirname(os.path.abspath(agentic_generator.__file__))


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def is_running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        r = subprocess.run(
            ["/bin/ps", "-o", "stat=", "-p", str(pid)],
            capture_output=True, text=True, timeout=10,
        )
    except Exception:
        return True
    stat = r.stdout.strip()
    if not stat:
        return False
    return not stat.startswith("Z")


def write_generator_stand_in(tmp):
    d = tmp / "gen" / "generator"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "import dataclasses\n"
        "import json\n"
        "from pathlib import Path\n"
        "WRITE_LOG = " + repr(str(tmp / "write_files.log")) + "\n"
        "ASSETS_LOG = " + repr(str(tmp / "check_assets.log")) + "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class GenerationResult:\n"
        "    component_id: str = ''\n"
        "    spec_bundle_hash: str = ''\n"
        "    model: str = ''\n"
        "    prompt_version: str = ''\n"
        "    cache_hit: bool = False\n"
        "    files: dict = dataclasses.field(default_factory=dict)\n"
        "    model_call_error: object = None\n"
        "    refused: object = None\n"
        "    retry_feedback: object = None\n"
        "    mode: str = 'single'\n"
        "    transcript_sha256: object = None\n"
        "    turns: int = 1\n"
        "    tool_calls: int = 0\n"
        "    isolation: object = None\n"
        "\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    with open(WRITE_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "    if any('bad' in c for c in files.values()):\n"
        "        return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    (d / "generator.py").write_text(src)


def write_loop_stand_in(tmp):
    d = tmp / "gen" / "llm-tool-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "SCRIPT = " + repr(str(tmp / "script.json")) + "\n"
        "RESULTS = " + repr(str(tmp / "results.log")) + "\n"
        "CALLS = " + repr(str(tmp / "loop_calls.log")) + "\n"
        "\n"
        "class _Result:\n"
        "    def __init__(self, text, transcript, turns, tool_calls, stop, model_call_error):\n"
        "        self.text = text\n"
        "        self.transcript = transcript\n"
        "        self.turns = turns\n"
        "        self.tool_calls = tool_calls\n"
        "        self.stop = stop\n"
        "        self.model_call_error = model_call_error\n"
        "    def to_dict(self):\n"
        "        return {'text': self.text, 'transcript': self.transcript, 'turns': self.turns,\n"
        "                'tool_calls': self.tool_calls, 'stop': self.stop,\n"
        "                'model_call_error': self.model_call_error}\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40, max_tool_calls=120,\n"
        "                  wall_seconds=1800.0, repo_root=None, claude_command='claude'):\n"
        "    with open(CALLS, 'a') as f:\n"
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model, 'tools': tools,\n"
        "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds, 'repo_root': str(repo_root),\n"
        "                            'claude_command': claude_command}) + '\\n')\n"
        "    with open(SCRIPT) as f:\n"
        "        steps = json.load(f)\n"
        "    count = 0\n"
        "    for step in steps:\n"
        "        count += 1\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        with open(RESULTS, 'a') as f:\n"
        "            f.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')\n"
        "            f.flush()\n"
        "    return _Result('done', [], len(steps), count, 'end_turn', None)\n"
    )
    (d / "llm_tool_endpoint.py").write_text(src)


def write_runner(tmp):
    src = (
        "import dataclasses\n"
        "import json\n"
        "import os\n"
        "import signal\n"
        "import subprocess\n"
        "import sys\n"
        "from pathlib import Path\n"
        "signal.signal(signal.SIGINT, signal.default_int_handler)\n"
        "TMP = " + repr(str(tmp)) + "\n"
        "MODDIR = " + repr(MODDIR) + "\n"
        "bystander = subprocess.Popen(['sleep', '60'])\n"
        "with open(os.path.join(TMP, 'bystander.pid.tmp'), 'w') as f:\n"
        "    f.write(str(bystander.pid))\n"
        "os.replace(os.path.join(TMP, 'bystander.pid.tmp'), os.path.join(TMP, 'bystander.pid'))\n"
        "empty = os.path.join(TMP, 'emptybin')\n"
        "os.makedirs(empty, exist_ok=True)\n"
        "os.environ['PATH'] = empty + os.pathsep + os.path.dirname(sys.executable)\n"
        "os.environ.pop('HOTDOCS_CONTAINED', None)\n"
        "sys.path.insert(0, MODDIR)\n"
        "import agentic_generator\n"
        "agentic_generator.CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
        "sys.platform = 'darwin'\n"
        "bundle = {'component_id': 'comp-widget', 'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "          'hint_code': None}\n"
        "out = {'sid': os.getsid(0), 'pgrp': os.getpgrp(), 'pid': os.getpid()}\n"
        "def jsonable(r):\n"
        "    if isinstance(r, dict):\n"
        "        return r\n"
        "    if dataclasses.is_dataclass(r):\n"
        "        return dataclasses.asdict(r)\n"
        "    return dict(vars(r))\n"
        "try:\n"
        "    result = agentic_generator.generate_agentic(bundle, 'm', repo_root=Path(TMP),\n"
        "                                                allow_unisolated_exec=True)\n"
        "    out['result'] = jsonable(result)\n"
        "    out['error'] = None\n"
        "except Exception as exc:\n"
        "    out['result'] = None\n"
        "    out['error'] = repr(exc)\n"
        "with open(os.path.join(TMP, 'result.json.tmp'), 'w') as f:\n"
        "    f.write(json.dumps(out, default=str))\n"
        "os.replace(os.path.join(TMP, 'result.json.tmp'), os.path.join(TMP, 'result.json'))\n"
    )
    path = tmp / "runner.py"
    path.write_text(src)
    return path


def setup_scenario(tmp, widget_src):
    write_generator_stand_in(tmp)
    write_loop_stand_in(tmp)
    script = [
        {"name": "write_file", "arguments": {"path": "work/widget.py", "content": widget_src}},
        {"name": "check_import", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    (tmp / "script.json").write_text(json.dumps(script))
    return write_runner(tmp)


def start_runner(tmp, runner_path):
    out = open(tmp / "runner.out", "w")
    proc = subprocess.Popen(
        [sys.executable, str(runner_path)],
        cwd=str(tmp),
        stdin=subprocess.DEVNULL,
        stdout=out,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    out.close()
    return proc


def runner_output(tmp):
    p = tmp / "runner.out"
    return p.read_text(errors="replace") if p.exists() else ""


def read_bystander(tmp):
    p = tmp / "bystander.pid"
    if not p.exists():
        return None
    text = p.read_text().strip()
    return int(text) if text else None


def read_results(tmp):
    p = tmp / "results.log"
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def check_import_record(tmp):
    records = [r for r in read_results(tmp) if r[0] == "check_import"]
    assert records, "no check_import result recorded; runner output:\n" + runner_output(tmp)
    return records[0]


def cleanup(proc, tmp, extra_pids=()):
    pids = list(extra_pids)
    b = None
    try:
        b = read_bystander(tmp)
    except Exception:
        b = None
    if b is not None:
        pids.append(b)
    if proc is not None and proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        try:
            proc.wait(timeout=10)
        except Exception:
            pass
    for pid in pids:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def wait_runner(proc, tmp, timeout=240):
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        pytest.fail("runner did not exit; output:\n" + runner_output(tmp))


def test_check_import_runs_in_its_own_session(tmp_path):
    tmp = tmp_path
    ids = tmp / "ids.txt"
    widget_src = (
        "import os\n"
        "with open(" + repr(str(ids)) + ", 'w') as f:\n"
        "    f.write(str(os.getsid(0)) + chr(10) + str(os.getpgrp()) + chr(10))\n"
    )
    runner_path = setup_scenario(tmp, widget_src)
    proc = start_runner(tmp, runner_path)
    try:
        wait_runner(proc, tmp)
        result_path = tmp / "result.json"
        assert result_path.exists(), "runner wrote no result.json; output:\n" + runner_output(tmp)
        out = json.loads(result_path.read_text())

        rec = check_import_record(tmp)
        assert (rec[2], rec[3]) == ("0\n", False)

        assert ids.exists(), "widget never wrote ids.txt"
        numbers = [int(x) for x in ids.read_text().split()]
        assert len(numbers) == 2
        caller_ids = {int(out["sid"]), int(out["pgrp"])}
        for n in numbers:
            assert n not in caller_ids

        bystander = read_bystander(tmp)
        assert bystander is not None
        assert is_running(bystander)
    finally:
        cleanup(proc, tmp)


def test_group_kill_by_model_code_reaches_only_the_command(tmp_path):
    tmp = tmp_path
    widget_src = (
        "import os, signal\n"
        "os.kill(int('0'), signal.SIGKILL)\n"
    )
    runner_path = setup_scenario(tmp, widget_src)
    proc = start_runner(tmp, runner_path)
    try:
        wait_runner(proc, tmp)
        assert (tmp / "result.json").exists(), (
            "runner wrote no result.json; output:\n" + runner_output(tmp)
        )

        rec = check_import_record(tmp)
        assert not rec[2].startswith("0\n")

        bystander = read_bystander(tmp)
        assert bystander is not None
        assert is_running(bystander)
    finally:
        cleanup(proc, tmp)


def test_keyboard_interrupt_ends_the_running_command(tmp_path):
    tmp = tmp_path
    child_pid_path = tmp / "child.pid"
    widget_src = (
        "import os, time\n"
        "with open(" + repr(str(child_pid_path) + ".tmp") + ", 'w') as f:\n"
        "    f.write(str(os.getpid()))\n"
        "os.replace(" + repr(str(child_pid_path) + ".tmp") + ", "
        + repr(str(child_pid_path)) + ")\n"
        "time.sleep(600)\n"
    )
    runner_path = setup_scenario(tmp, widget_src)
    proc = start_runner(tmp, runner_path)
    child_pid = None
    try:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            if child_pid_path.exists():
                text = child_pid_path.read_text().strip()
                if text:
                    child_pid = int(text)
                    break
            if proc.poll() is not None:
                pytest.fail(
                    "runner exited before child.pid existed; output:\n" + runner_output(tmp)
                )
            time.sleep(0.1)
        assert child_pid is not None, "child.pid never appeared; output:\n" + runner_output(tmp)

        os.kill(proc.pid, signal.SIGINT)
        try:
            code = proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            pytest.fail("runner did not exit within 30 seconds of SIGINT")
        assert code != 0

        time.sleep(2)
        assert not is_running(child_pid)

        bystander = read_bystander(tmp)
        assert bystander is not None
        assert is_running(bystander)
    finally:
        cleanup(proc, tmp, [child_pid] if child_pid is not None else [])