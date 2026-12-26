# hotdocs-criterion: sha256:c0f8468680aa2df32851ce87289c671a5cff0e1d1275ad62a5216e8ee9862475
import hashlib
import json
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


TRANSCRIPT = [{"role": "user", "content": "p"}]

FIRST_SCRIPT = [
    {"name": "write_file", "arguments": {"path": "work/widget_maker/__init__.py", "content": "A = 1"}},
    {"name": "write_file", "arguments": {"path": "work/widget_maker/core.py", "content": "B = 2"}},
    {"name": "finish", "arguments": {"summary": "done"}},
]

NOTES_SCRIPT = [
    {"name": "write_file", "arguments": {"path": "work/notes.py", "content": "N = 1"}},
    {"name": "finish", "arguments": {"summary": "done"}},
]

EXPECTED_FILES = {"widget_maker/__init__.py": "A = 1", "widget_maker/core.py": "B = 2"}


def write_generator_stand_in(repo_root, log_dir):
    src = (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "\n"
        "LOG_DIR = " + repr(str(log_dir)) + "\n"
        "\n"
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
        "\n"
        "def _log(name, record):\n"
        "    with open(os.path.join(LOG_DIR, name), 'a') as f:\n"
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
        "    _log('write_files.log', {'component_id': component_id, 'files': dict(files),\n"
        "                             'repo_root': None if repo_root is None else str(repo_root)})\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    _log('check_assets.log', {'component_id': component_id, 'files': dict(files),\n"
        "                              'repo_root': None if repo_root is None else str(repo_root)})\n"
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
    path = Path(repo_root) / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src, encoding="utf-8")


def write_loop_stand_in(repo_root, log_dir, script_path):
    src = (
        "import json\n"
        "import os\n"
        "\n"
        "LOG_DIR = " + repr(str(log_dir)) + "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "TRANSCRIPT = " + repr(TRANSCRIPT) + "\n"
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
        "def _log(name, record):\n"
        "    with open(os.path.join(LOG_DIR, name), 'a') as f:\n"
        "        f.write(json.dumps(record, default=str) + '\\n')\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    _log('loop_args.log', {'model': model, 'tools': [t.get('name') for t in tools],\n"
        "                           'max_turns': max_turns, 'max_tool_calls': max_tool_calls})\n"
        "    with open(SCRIPT) as f:\n"
        "        steps = json.load(f)\n"
        "    for step in steps:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        _log('steps.log', {'name': step['name'], 'arguments': step['arguments'],\n"
        "                           'text': text, 'is_error': is_error})\n"
        "    return ToolLoopResult(text='done', transcript=list(TRANSCRIPT), turns=3,\n"
        "                          tool_calls=3, stop='end_turn', model_call_error=None)\n"
    )
    path = Path(repo_root) / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(src, encoding="utf-8")


def setup(tmp_path, script):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps(script), encoding="utf-8")
    write_generator_stand_in(repo_root, log_dir)
    write_loop_stand_in(repo_root, log_dir, script_path)
    return repo_root, log_dir


def read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_cold_mode_candidate_written_and_result_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    repo_root, log_dir = setup(tmp_path, FIRST_SCRIPT)
    bundle = {"component_id": "comp-widget-maker", "spec_bundle_hash": "sha256:h", "hint_code": None}

    result = agentic_generator.generate_agentic(bundle, "m", ["R-W-1"], repo_root=repo_root)

    steps = read_log(log_dir / "steps.log")
    assert [s["is_error"] for s in steps] == [False, False, False], steps

    assert field(result, "model_call_error") is None
    assert field(result, "files") == EXPECTED_FILES
    assert field(result, "mode") == "agentic"
    assert field(result, "cache_hit") is False
    assert field(result, "prompt_version") == "agent-v2"
    assert field(result, "retry_feedback") == ["R-W-1"]
    assert field(result, "spec_bundle_hash") == "sha256:h"
    assert field(result, "turns") == 3
    assert field(result, "tool_calls") == 3
    expected_sha = "sha256:" + hashlib.sha256(
        json.dumps(TRANSCRIPT, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    assert field(result, "transcript_sha256") == expected_sha

    writes = read_log(log_dir / "write_files.log")
    assert len(writes) == 1, writes
    assert writes[0]["component_id"] == "comp-widget-maker"
    assert writes[0]["files"] == EXPECTED_FILES


def test_missing_module_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    repo_root, log_dir = setup(tmp_path, NOTES_SCRIPT)
    bundle = {"component_id": "comp-widget-maker", "spec_bundle_hash": "sha256:h", "hint_code": None}

    result = agentic_generator.generate_agentic(bundle, "m", ["R-W-1"], repo_root=repo_root)

    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == "missing_module"
    assert read_log(log_dir / "write_files.log") == []


def test_hint_mode_returns_script_files_and_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    repo_root, log_dir = setup(tmp_path, FIRST_SCRIPT)
    bundle = {"component_id": "comp-widget-maker", "spec_bundle_hash": "sha256:h", "hint_code": {"x.py": "1"}}

    result = agentic_generator.generate_agentic(bundle, "m", ["R-W-1"], repo_root=repo_root)

    assert field(result, "model_call_error") is None
    assert field(result, "files") == EXPECTED_FILES
    assert field(result, "files") != {"x.py": "1"}
    assert read_log(log_dir / "write_files.log") == []