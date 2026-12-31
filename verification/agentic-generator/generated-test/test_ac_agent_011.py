# hotdocs-criterion: sha256:324dad8d6b99cee64cce874fb60b1269f023fbcd0074c89456c082351475c6c4
import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SOURCE_TAIL = (
    "\n"
    "@dataclass\n"
    "class GenerationResult:\n"
    "    component_id: str = ''\n"
    "    spec_bundle_hash: str = ''\n"
    "    model: str = ''\n"
    "    prompt_version: str = ''\n"
    "    cache_hit: bool = False\n"
    "    files: dict = dataclass_field(default_factory=dict)\n"
    "    model_call_error: object = None\n"
    "    refused: object = None\n"
    "    retry_feedback: object = None\n"
    "    mode: str = 'single'\n"
    "    transcript_sha256: object = None\n"
    "    turns: int = 1\n"
    "    tool_calls: int = 0\n"
    "    isolation: object = None\n"
    "\n"
    "\n"
    "def _record(name, payload):\n"
    "    with open(os.path.join(LOG_DIR, name), 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(payload, sort_keys=True, default=str) + '\\n')\n"
    "\n"
    "\n"
    "def check_write_allowed(bundle, repo_root=None):\n"
    "    return None\n"
    "\n"
    "\n"
    "def render_prompt_sections(bundle, retry_feedback=None):\n"
    "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
    "\n"
    "\n"
    "def write_files(component_id, files, repo_root=None):\n"
    "    _record('write_files.log', {'component_id': component_id, 'files': files, 'repo_root': str(repo_root)})\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _record('check_assets.log', {'component_id': component_id, 'files': files, 'repo_root': str(repo_root)})\n"
    "    for content in files.values():\n"
    "        if 'bad' in content:\n"
    "            return ('malformed_layout', ['static/app.txt: bad'])\n"
    "    return (None, [])\n"
    "\n"
    "\n"
    "def check_asset_environment(component_id, repo_root=None):\n"
    "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
    "        return ('environment', ['fake needs fakeprog >= 2'])\n"
    "    return (None, [])\n"
)


def write_generator_stand_in(repo_root, log_dir):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass\n"
        "from dataclasses import field as dataclass_field\n"
        "from pathlib import Path\n"
        "\n"
        "LOG_DIR = " + repr(str(log_dir)) + "\n"
        + GENERATOR_SOURCE_TAIL
    )
    path.write_text(source, encoding="utf-8")


def write_loop_stand_in(repo_root, calls_log, script_path, steps_log):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "import os\n"
        "\n"
        "CALLS_LOG = " + repr(str(calls_log)) + "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "STEPS_LOG = " + repr(str(steps_log)) + "\n"
        "\n"
        "\n"
        "class ToolUseUnsupported(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class ToolLoopResult:\n"
        "    def __init__(self, text, transcript, turns, tool_calls, stop, model_call_error):\n"
        "        self.text = text\n"
        "        self.transcript = transcript\n"
        "        self.turns = turns\n"
        "        self.tool_calls = tool_calls\n"
        "        self.stop = stop\n"
        "        self.model_call_error = model_call_error\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'text': self.text, 'transcript': self.transcript, 'turns': self.turns,\n"
        "                'tool_calls': self.tool_calls, 'stop': self.stop,\n"
        "                'model_call_error': self.model_call_error}\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(CALLS_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'model': model, 'tools': [t['name'] for t in tools],\n"
        "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds, 'repo_root': str(repo_root),\n"
        "                            'claude_command': claude_command}) + '\\n')\n"
        "    script = []\n"
        "    if os.path.exists(SCRIPT):\n"
        "        with open(SCRIPT, encoding='utf-8') as f:\n"
        "            script = json.load(f)\n"
        "    calls = 0\n"
        "    for step in script:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        calls += 1\n"
        "        with open(STEPS_LOG, 'a', encoding='utf-8') as f:\n"
        "            f.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')\n"
        "    return ToolLoopResult('done', [], calls + 1, calls, 'end_turn', None)\n"
    )
    path.write_text(source, encoding="utf-8")


def write_engine_stand_in(tmp):
    path = tmp / "bin" / "engine"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "#!" + sys.executable + "\n"
        "import json\n"
        "import os\n"
        "import sys\n"
        "\n"
        "TMP = " + repr(str(tmp)) + "\n"
        "args = sys.argv[1:]\n"
        "with open(os.path.join(TMP, 'engine.log'), 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(args) + '\\n')\n"
        "if args[:1] == ['--version']:\n"
        "    print('podman version 6.2.1')\n"
        "    sys.exit(0)\n"
        "if args[:1] == ['info']:\n"
        "    sys.exit(0)\n"
        "if args[:2] == ['image', 'inspect']:\n"
        "    sys.exit(1 if os.path.exists(os.path.join(TMP, 'NO_IMAGE')) else 0)\n"
        "if args[:1] == ['build']:\n"
        "    src = args[args.index('--file') + 1]\n"
        "    with open(src, encoding='utf-8', newline='') as f:\n"
        "        text = f.read()\n"
        "    with open(os.path.join(TMP, 'containerfile.log'), 'a', encoding='utf-8', newline='') as f:\n"
        "        f.write(text)\n"
        "    if os.path.exists(os.path.join(TMP, 'BUILD_FAILS')):\n"
        "        print('step 1')\n"
        "        print('boom')\n"
        "        sys.stdout.flush()\n"
        "        sys.exit(1)\n"
        "    sys.exit(0)\n"
        "if args[:1] == ['run']:\n"
        "    print('ran')\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n"
    )
    path.write_text(source, encoding="utf-8")
    os.chmod(path, 0o755)
    return path


def setup(tmp_path, monkeypatch, script):
    tmp = tmp_path
    repo_root = tmp / "repo"
    repo_root.mkdir()
    logs = tmp / "logs"
    logs.mkdir()
    write_generator_stand_in(repo_root, logs)
    calls_log = logs / "loop_calls.log"
    script_path = tmp / "script.json"
    script_path.write_text(json.dumps(script), encoding="utf-8")
    write_loop_stand_in(repo_root, calls_log, script_path, logs / "loop_steps.log")
    engine = write_engine_stand_in(tmp)
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", (str(engine),))
    assert not (repo_root / "gen" / "kind-python").exists()
    return tmp, repo_root, calls_log


def bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }


def read_engine_log(tmp):
    path = tmp / "engine.log"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def loop_calls(calls_log):
    if not calls_log.exists():
        return 0
    return len([line for line in calls_log.read_text(encoding="utf-8").splitlines() if line.strip()])


def test_failed_image_build_ends_generation(tmp_path, monkeypatch):
    tmp, repo_root, calls_log = setup(tmp_path, monkeypatch, [])
    (tmp / "NO_IMAGE").write_text("", encoding="utf-8")
    (tmp / "BUILD_FAILS").write_text("", encoding="utf-8")

    result = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo_root)

    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "agentic sandbox: image build failed: boom",
    }
    assert field(result, "mode") == "agentic"
    assert field(result, "turns") == 0
    assert field(result, "tool_calls") == 0
    assert loop_calls(calls_log) == 0

    text = (
        "FROM docker.io/library/python:"
        + str(sys.version_info[0]) + "." + str(sys.version_info[1]) + "-slim\n"
        + "RUN pip install --no-cache-dir pytest==" + pytest.__version__ + "\n"
    )
    containerfile_log = (tmp / "containerfile.log").read_bytes().decode("utf-8")
    assert containerfile_log == text

    tag = "localhost/hotdocs-agent:" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    lines = read_engine_log(tmp)
    inspect_line = ["image", "inspect", tag]
    assert inspect_line in lines
    inspect_index = lines.index(inspect_line)

    build_lines = [(i, line) for i, line in enumerate(lines) if line and line[0] == "build"]
    assert len(build_lines) >= 1
    build_index, build_line = build_lines[0]
    assert build_index > inspect_index
    assert len(build_line) == 6
    d = build_line[5]
    assert build_line == ["build", "--tag", tag, "--file", d + "/Containerfile", d]
    assert not os.path.exists(d)


def test_present_image_is_not_built(tmp_path, monkeypatch):
    script = [
        {"name": "write_file", "arguments": {"path": "work/widget.py", "content": "VALUE = 1\n"}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    tmp, repo_root, calls_log = setup(tmp_path, monkeypatch, script)
    assert not (tmp / "NO_IMAGE").exists()
    assert not (tmp / "BUILD_FAILS").exists()

    agentic_generator.generate_agentic(bundle(), "m", repo_root=repo_root)

    lines = read_engine_log(tmp)
    assert [line for line in lines if line and line[0] == "build"] == []
    assert loop_calls(calls_log) == 1