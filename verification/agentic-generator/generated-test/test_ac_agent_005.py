# hotdocs-criterion: sha256:281a2d67ac03e0c134ba178185a1a3173b327280d1d913e5efa4f17528a51f21
import hashlib
import json
from pathlib import Path

import agentic_generator


TRANSCRIPT = [{"role": "user", "content": "p"}]

FIRST_SCRIPT = [
    {
        "name": "write_file",
        "arguments": {"path": "work/widget_maker/__init__.py", "content": "A = 1"},
    },
    {
        "name": "write_file",
        "arguments": {"path": "work/widget_maker/core.py", "content": "B = 2"},
    },
    {"name": "finish", "arguments": {"summary": "done"}},
]

NOTES_SCRIPT = [
    {
        "name": "write_file",
        "arguments": {"path": "work/notes.py", "content": "N = 1"},
    },
    {"name": "finish", "arguments": {"summary": "done"}},
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generator_source(logs):
    return (
        "import json\n"
        "import dataclasses\n"
        "from dataclasses import dataclass\n"
        "\n"
        "WRITE_LOG = " + repr(str(logs / "write_files.log")) + "\n"
        "CHECK_LOG = " + repr(str(logs / "check_assets.log")) + "\n"
        "\n"
        "\n"
        "@dataclass\n"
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
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
        "\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    with open(WRITE_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps([component_id, dict(files), None if repo_root is None else str(repo_root)]) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(CHECK_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps([component_id, dict(files), None if repo_root is None else str(repo_root)]) + '\\n')\n"
        "    for content in files.values():\n"
        "        if 'bad' in content:\n"
        "            return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    from pathlib import Path\n"
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )


def _loop_source(logs, script_path):
    return (
        "import json\n"
        "import dataclasses\n"
        "from dataclasses import dataclass\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "ARGS_LOG = " + repr(str(logs / "loop_args.log")) + "\n"
        "CALLS_LOG = " + repr(str(logs / "loop_calls.log")) + "\n"
        "TRANSCRIPT = " + repr(TRANSCRIPT) + "\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class ToolLoopResult:\n"
        "    text: str = ''\n"
        "    transcript: list = dataclasses.field(default_factory=list)\n"
        "    turns: int = 0\n"
        "    tool_calls: int = 0\n"
        "    stop: str = 'end_turn'\n"
        "    model_call_error: object = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'text': self.text,\n"
        "            'transcript': self.transcript,\n"
        "            'turns': self.turns,\n"
        "            'tool_calls': self.tool_calls,\n"
        "            'stop': self.stop,\n"
        "            'model_call_error': self.model_call_error,\n"
        "        }\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(ARGS_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({\n"
        "            'system': system, 'prompt': prompt, 'model': model,\n"
        "            'tools': tools, 'max_turns': max_turns,\n"
        "            'max_tool_calls': max_tool_calls, 'wall_seconds': wall_seconds,\n"
        "            'repo_root': None if repo_root is None else str(repo_root),\n"
        "            'claude_command': claude_command,\n"
        "        }, default=str) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as f:\n"
        "        steps = json.load(f)\n"
        "    for step in steps:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        with open(CALLS_LOG, 'a', encoding='utf-8') as f:\n"
        "            f.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')\n"
        "    return ToolLoopResult(text='done', transcript=[dict(m) for m in TRANSCRIPT],\n"
        "                          turns=3, tool_calls=3, stop='end_turn',\n"
        "                          model_call_error=None)\n"
    )


def _setup(root, script):
    root.mkdir(parents=True, exist_ok=True)
    logs = root / "logs"
    logs.mkdir()
    script_path = logs / "script.json"
    script_path.write_text(json.dumps(script), encoding="utf-8")

    gen_dir = root / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(_generator_source(logs), encoding="utf-8")

    loop_dir = root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        _loop_source(logs, script_path), encoding="utf-8"
    )
    return logs


def _read_lines(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _bundle(hint_code=None):
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:h",
        "hint_code": hint_code,
    }


EXPECTED_FILES = {"widget_maker/__init__.py": "A = 1", "widget_maker/core.py": "B = 2"}


def test_cold_mode_candidate_and_result_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    root = tmp_path / "repo"
    logs = _setup(root, FIRST_SCRIPT)

    result = agentic_generator.generate_agentic(
        _bundle(), "m", ["R-W-1"], repo_root=root
    )

    assert field(result, "model_call_error") is None
    assert dict(field(result, "files")) == EXPECTED_FILES
    assert field(result, "mode") == "agentic"
    assert field(result, "cache_hit") is False
    assert field(result, "prompt_version") == "agent-v2"
    assert list(field(result, "retry_feedback")) == ["R-W-1"]
    assert field(result, "spec_bundle_hash") == "sha256:h"
    assert field(result, "turns") == 3
    assert field(result, "tool_calls") == 3
    expected_hash = "sha256:" + hashlib.sha256(
        json.dumps(TRANSCRIPT, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    assert field(result, "transcript_sha256") == expected_hash

    writes = _read_lines(logs / "write_files.log")
    assert len(writes) == 1
    assert writes[0][0] == "comp-widget-maker"
    assert writes[0][1] == EXPECTED_FILES


def test_missing_module_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    root = tmp_path / "repo"
    logs = _setup(root, NOTES_SCRIPT)

    result = agentic_generator.generate_agentic(
        _bundle(), "m", ["R-W-1"], repo_root=root
    )

    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == "missing_module"
    assert _read_lines(logs / "write_files.log") == []


def test_hint_mode_returns_written_files_not_hint_code(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    root = tmp_path / "repo"
    logs = _setup(root, FIRST_SCRIPT)

    result = agentic_generator.generate_agentic(
        _bundle(hint_code={"x.py": "1"}), "m", ["R-W-1"], repo_root=root
    )

    assert field(result, "model_call_error") is None
    assert dict(field(result, "files")) == EXPECTED_FILES
    assert _read_lines(logs / "write_files.log") == []