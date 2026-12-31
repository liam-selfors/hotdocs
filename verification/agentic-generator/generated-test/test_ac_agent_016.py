# hotdocs-criterion: sha256:cd3cf1791737f6b3eb12d59e3cbb509c11df4d8bbd095b35150154e41ae662a8
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import agentic_generator


MODULE_DIR = str(Path(agentic_generator.__file__).resolve().parent)


RUNNER_SOURCE = (
    "import json\n"
    "import os\n"
    "import signal\n"
    "import subprocess\n"
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "signal.signal(signal.SIGINT, signal.default_int_handler)\n"
    "\n"
    "tmp = sys.argv[1]\n"
    "module_dir = sys.argv[2]\n"
    "\n"
    "bystander = subprocess.Popen(['sleep', '60'], stdin=subprocess.DEVNULL,\n"
    "                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
    "part = os.path.join(tmp, 'bystander.pid.part')\n"
    "with open(part, 'w') as f:\n"
    "    f.write(str(bystander.pid))\n"
    "os.replace(part, os.path.join(tmp, 'bystander.pid'))\n"
    "\n"
    "empty = os.path.join(tmp, 'emptybin')\n"
    "os.makedirs(empty, exist_ok=True)\n"
    "os.environ['PATH'] = empty + os.pathsep + os.path.dirname(sys.executable)\n"
    "os.environ.pop('HOTDOCS_CONTAINED', None)\n"
    "sys.platform = 'darwin'\n"
    "\n"
    "sys.path.insert(0, module_dir)\n"
    "import agentic_generator\n"
    "agentic_generator.CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
    "\n"
    "bundle = {\n"
    "    'component_id': 'comp-widget',\n"
    "    'spec_bundle_hash': 'sha256:' + 'a' * 64,\n"
    "    'hint_code': None,\n"
    "}\n"
    "\n"
    "def field(value, name):\n"
    "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
    "\n"
    "result = agentic_generator.generate_agentic(\n"
    "    bundle, 'm', repo_root=Path(tmp), allow_unisolated_exec=True)\n"
    "\n"
    "out = {\n"
    "    'sid': os.getsid(0),\n"
    "    'pgrp': os.getpgrp(),\n"
    "    'model_call_error': field(result, 'model_call_error'),\n"
    "    'isolation': field(result, 'isolation'),\n"
    "    'files': field(result, 'files'),\n"
    "}\n"
    "part = os.path.join(tmp, 'result.json.part')\n"
    "with open(part, 'w') as f:\n"
    "    json.dump(out, f, default=str)\n"
    "os.replace(part, os.path.join(tmp, 'result.json'))\n"
)


def _generator_stand_in(log_path):
    return (
        "import json\n"
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(kind, payload):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps([kind, payload], default=str) + '\\n')\n"
        "\n"
        "@dataclass\n"
        "class GenerationResult:\n"
        "    component_id: str = ''\n"
        "    spec_bundle_hash: str = ''\n"
        "    model: str = ''\n"
        "    prompt_version: str = ''\n"
        "    cache_hit: bool = False\n"
        "    files: dict = field(default_factory=dict)\n"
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
        "    _log('write_files', [component_id, files, repo_root])\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    _log('check_assets', [component_id, files, repo_root])\n"
        "    for content in files.values():\n"
        "        if 'bad' in content:\n"
        "            return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )


def _loop_stand_in(script_path, args_log, calls_log):
    return (
        "import json\n"
        "from dataclasses import dataclass, field, asdict\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "ARGS_LOG = " + repr(str(args_log)) + "\n"
        "CALLS_LOG = " + repr(str(calls_log)) + "\n"
        "\n"
        "@dataclass\n"
        "class ToolLoopResult:\n"
        "    text: str = ''\n"
        "    transcript: list = field(default_factory=list)\n"
        "    turns: int = 0\n"
        "    tool_calls: int = 0\n"
        "    stop: str = 'end_turn'\n"
        "    model_call_error: object = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return asdict(self)\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    record = {\n"
        "        'system': system, 'prompt': prompt, 'model': model, 'tools': tools,\n"
        "        'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
        "        'wall_seconds': wall_seconds, 'repo_root': repo_root,\n"
        "        'claude_command': claude_command,\n"
        "    }\n"
        "    with open(ARGS_LOG, 'a') as f:\n"
        "        f.write(json.dumps(record, default=str) + '\\n')\n"
        "    with open(SCRIPT) as f:\n"
        "        steps = json.load(f)\n"
        "    count = 0\n"
        "    for name, arguments in steps:\n"
        "        count += 1\n"
        "        text, is_error = execute(name, arguments)\n"
        "        with open(CALLS_LOG, 'a') as f:\n"
        "            f.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
        "    return ToolLoopResult(text='done', transcript=[], turns=len(steps) + 1,\n"
        "                          tool_calls=count, stop='end_turn', model_call_error=None)\n"
    )


def _setup(tmp, widget_source):
    gen_dir = tmp / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(_generator_stand_in(tmp / "generator.log"))
    loop_dir = tmp / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        _loop_stand_in(tmp / "script.json", tmp / "loop_args.log", tmp / "calls.jsonl")
    )
    script = [
        ["write_file", {"path": "work/widget.py", "content": widget_source}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    (tmp / "script.json").write_text(json.dumps(script))
    runner_dir = tmp / "runner_dir"
    runner_dir.mkdir()
    (runner_dir / "runner.py").write_text(RUNNER_SOURCE)


def _start_runner(tmp):
    out = open(tmp / "runner.out", "w")
    err = open(tmp / "runner.err", "w")
    try:
        proc = subprocess.Popen(
            [sys.executable, str(tmp / "runner_dir" / "runner.py"), str(tmp), MODULE_DIR],
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            start_new_session=True,
        )
    finally:
        out.close()
        err.close()
    return proc


def _runner_output(tmp):
    def read(name):
        p = tmp / name
        return p.read_text(errors="replace") if p.exists() else ""
    return "runner stdout:\n" + read("runner.out") + "\nrunner stderr:\n" + read("runner.err")


def _read_pid(path):
    try:
        text = path.read_text().strip()
    except OSError:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _is_running(pid):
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
    except (OSError, subprocess.TimeoutExpired):
        return True
    stat = r.stdout.strip()
    if not stat:
        return r.returncode == 0
    return not stat.startswith("Z")


def _cleanup(proc, tmp):
    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    for name in ("bystander.pid", "child.pid"):
        pid = _read_pid(tmp / name)
        if pid and _is_running(pid):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass


def _calls(tmp):
    path = tmp / "calls.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _check_import_record(tmp):
    for name, arguments, text, is_error in _calls(tmp):
        if name == "check_import":
            return text, is_error
    return None


def test_check_import_runs_in_its_own_session(tmp_path):
    tmp = tmp_path
    ids = tmp / "ids.txt"
    widget = (
        "import os\n"
        "_p = " + repr(str(ids)) + "\n"
        "with open(_p + '.part', 'w') as f:\n"
        "    f.write(str(os.getsid(0)) + ' ' + str(os.getpgrp()))\n"
        "os.replace(_p + '.part', _p)\n"
    )
    _setup(tmp, widget)
    proc = _start_runner(tmp)
    try:
        try:
            proc.wait(timeout=240)
        except subprocess.TimeoutExpired:
            raise AssertionError("runner did not finish\n" + _runner_output(tmp))
        assert (tmp / "result.json").exists(), (
            "runner wrote no result.json (exit " + repr(proc.returncode) + ")\n" + _runner_output(tmp)
        )
        result = json.loads((tmp / "result.json").read_text())

        record = _check_import_record(tmp)
        assert record is not None, "check_import was never answered\n" + _runner_output(tmp)
        assert record[0] == "0\n" and record[1] is False, (
            "check_import recorded " + repr(record) + "\n" + _runner_output(tmp)
        )

        assert ids.exists(), "widget.py never wrote ids.txt"
        numbers = [int(x) for x in ids.read_text().split()]
        assert len(numbers) == 2
        runner_ids = {result["sid"], result["pgrp"]}
        for n in numbers:
            assert n not in runner_ids, (
                "command shares session or group with the runner: ids "
                + repr(numbers) + ", runner " + repr(sorted(runner_ids))
            )

        bystander = _read_pid(tmp / "bystander.pid")
        assert bystander is not None, "runner wrote no bystander.pid"
        assert _is_running(bystander), "the bystander is not running"
    finally:
        _cleanup(proc, tmp)


def test_kill_of_group_zero_reaches_only_the_command(tmp_path):
    tmp = tmp_path
    widget = "import os, signal\nos.kill(int('0'), signal.SIGKILL)\n"
    _setup(tmp, widget)
    proc = _start_runner(tmp)
    try:
        try:
            proc.wait(timeout=240)
        except subprocess.TimeoutExpired:
            raise AssertionError("runner did not finish\n" + _runner_output(tmp))
        assert (tmp / "result.json").exists(), (
            "runner wrote no result.json (exit " + repr(proc.returncode) + ")\n" + _runner_output(tmp)
        )

        record = _check_import_record(tmp)
        assert record is not None, "check_import was never answered\n" + _runner_output(tmp)
        assert not record[0].startswith("0\n"), (
            "check_import recorded " + repr(record)
        )

        bystander = _read_pid(tmp / "bystander.pid")
        assert bystander is not None, "runner wrote no bystander.pid"
        assert _is_running(bystander), "the bystander is not running"
    finally:
        _cleanup(proc, tmp)


def test_keyboard_interrupt_ends_the_running_command(tmp_path):
    tmp = tmp_path
    child_pid_path = tmp / "child.pid"
    widget = (
        "import os, time\n"
        "_p = " + repr(str(child_pid_path)) + "\n"
        "with open(_p + '.part', 'w') as f:\n"
        "    f.write(str(os.getpid()))\n"
        "os.replace(_p + '.part', _p)\n"
        "time.sleep(600)\n"
    )
    _setup(tmp, widget)
    proc = _start_runner(tmp)
    try:
        deadline = time.monotonic() + 180
        while not child_pid_path.exists():
            if proc.poll() is not None:
                raise AssertionError(
                    "runner exited before child.pid existed (exit "
                    + repr(proc.returncode) + ")\n" + _runner_output(tmp)
                )
            if time.monotonic() > deadline:
                raise AssertionError("child.pid never appeared\n" + _runner_output(tmp))
            time.sleep(0.1)
        child = _read_pid(child_pid_path)
        assert child is not None, "child.pid holds no pid"

        os.kill(proc.pid, signal.SIGINT)
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            raise AssertionError(
                "runner did not exit within 30 seconds of SIGINT\n" + _runner_output(tmp)
            )
        assert proc.returncode != 0, "runner exited 0 after SIGINT\n" + _runner_output(tmp)

        time.sleep(2)
        assert not _is_running(child), "the command " + str(child) + " is still running"

        bystander = _read_pid(tmp / "bystander.pid")
        assert bystander is not None, "runner wrote no bystander.pid"
        assert _is_running(bystander), "the bystander is not running"
    finally:
        _cleanup(proc, tmp)