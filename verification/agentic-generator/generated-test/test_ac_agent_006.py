# hotdocs-criterion: sha256:9068a8b6ac4fede2c0bdb016ee62b2918038906a49a7612030ba8aed3c52bc00
import json
import os
import sys
from pathlib import Path

import pytest

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SOURCE_TEMPLATE_HEAD = (
    "import dataclasses\n"
    "import json\n"
    "import os\n"
    "\n"
)

GENERATOR_SOURCE_BODY = (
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
    "\n"
    "def _log(path, record):\n"
    "    with open(path, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(record) + '\\n')\n"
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
    "    _log(WRITE_LOG, {'component_id': component_id, 'files': dict(files),\n"
    "                     'repo_root': None if repo_root is None else str(repo_root)})\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _log(CHECK_LOG, {'component_id': component_id, 'files': dict(files),\n"
    "                     'repo_root': None if repo_root is None else str(repo_root)})\n"
    "    for content in files.values():\n"
    "        if 'bad' in content:\n"
    "            return ('malformed_layout', ['static/app.txt: bad'])\n"
    "    return (None, [])\n"
    "\n"
    "\n"
    "def check_asset_environment(component_id, repo_root=None):\n"
    "    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), 'NO_ENV')):\n"
    "        return ('environment', ['fake needs fakeprog >= 2'])\n"
    "    return (None, [])\n"
)

LOOP_SOURCE_BODY = (
    "class _Result:\n"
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
    "def _log(record):\n"
    "    with open(LOOP_LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(record) + '\\n')\n"
    "\n"
    "\n"
    "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
    "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
    "                  claude_command='claude'):\n"
    "    _log({'call': 'run_tool_loop', 'model': model, 'tool_count': len(tools),\n"
    "          'max_turns': max_turns, 'max_tool_calls': max_tool_calls})\n"
    "    with open(SCRIPT_PATH, encoding='utf-8') as f:\n"
    "        script = json.load(f)\n"
    "    calls = 0\n"
    "    transcript = []\n"
    "    for step in script['steps']:\n"
    "        text, is_error = execute(step['name'], step['arguments'])\n"
    "        calls += 1\n"
    "        _log({'call': 'step', 'name': step['name'], 'arguments': step['arguments'],\n"
    "              'text': text, 'is_error': bool(is_error)})\n"
    "        transcript.append({'role': 'user', 'content': text})\n"
    "    return _Result('', transcript, 1, calls, script['stop'], script['model_call_error'])\n"
)


def write_generator_stand_in(repo_root, write_log, check_log):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        GENERATOR_SOURCE_TEMPLATE_HEAD
        + "WRITE_LOG = " + repr(str(write_log)) + "\n"
        + "CHECK_LOG = " + repr(str(check_log)) + "\n"
        + "\n\n"
        + GENERATOR_SOURCE_BODY
    )
    path.write_text(source, encoding="utf-8")


def write_loop_stand_in(repo_root, script_path, loop_log):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        + "SCRIPT_PATH = " + repr(str(script_path)) + "\n"
        + "LOOP_LOG = " + repr(str(loop_log)) + "\n"
        + "\n\n"
        + LOOP_SOURCE_BODY
    )
    path.write_text(source, encoding="utf-8")


@pytest.mark.parametrize(
    "stop, category",
    [
        ("budget_exhausted", "agent_budget_exhausted"),
        ("end_turn", "agent_unfinished"),
        ("error", "rate_limit"),
    ],
)
def test_ac_agent_006_no_finish_writes_nothing(tmp_path, monkeypatch, stop, category):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    write_log = logs / "write_files.log"
    check_log = logs / "check_assets.log"
    loop_log = logs / "loop.log"
    script_path = logs / "script.json"

    loop_error = None
    if stop == "error":
        loop_error = {"category": "rate_limit", "message": "m"}

    script = {
        "steps": [
            {
                "name": "write_file",
                "arguments": {
                    "path": "work/widget.py",
                    "content": "def widget():\n    return 1\n",
                },
            }
        ],
        "stop": stop,
        "model_call_error": loop_error,
    }
    script_path.write_text(json.dumps(script), encoding="utf-8")

    write_generator_stand_in(repo_root, write_log, check_log)
    write_loop_stand_in(repo_root, script_path, loop_log)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    result = agentic_generator.generate_agentic(
        bundle, "anthropic:fake-model", None, repo_root=repo_root
    )

    # The loop stand-in actually ran and its script's write reached the sandbox.
    assert loop_log.is_file()
    loop_records = [
        json.loads(line)
        for line in loop_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert any(r.get("call") == "run_tool_loop" for r in loop_records)
    steps = [r for r in loop_records if r.get("call") == "step"]
    assert len(steps) == 1
    assert steps[0]["name"] == "write_file"

    # files is empty
    files = field(result, "files")
    assert files is not None
    assert len(files) == 0

    # write_files was never called
    if write_log.exists():
        assert write_log.read_text(encoding="utf-8").strip() == ""

    # nothing written under gen/widget/
    widget_dir = repo_root / "gen" / "widget"
    assert not (widget_dir / "widget.py").exists()

    # model_call_error's category is <category>
    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == category
    message = field(error, "message")
    assert isinstance(message, str)
    assert message != ""
    if stop == "error":
        assert error == {"category": "rate_limit", "message": "m"}