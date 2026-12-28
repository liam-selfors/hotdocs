# hotdocs-criterion: sha256:0df0cb831559de05778469011e009c961e14f82bc3aa2c0e42484fa6f292eaae
import hashlib
import json
import os
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SOURCE_BODY = (
    "import json\n"
    "import os\n"
    "from dataclasses import dataclass, field\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def _log(name, record):\n"
    "    with open(os.path.join(LOG_DIR, name), 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(record, default=str) + '\\n')\n"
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
    "                             'repo_root': str(repo_root)})\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _log('check_assets.log', {'component_id': component_id, 'files': dict(files),\n"
    "                              'repo_root': str(repo_root)})\n"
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


LOOP_SOURCE_BODY = (
    "import json\n"
    "import os\n"
    "from dataclasses import dataclass, field, asdict\n"
    "\n"
    "\n"
    "def _log(name, record):\n"
    "    with open(os.path.join(LOG_DIR, name), 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(record, default=str) + '\\n')\n"
    "\n"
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
    "\n"
    "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
    "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
    "                  claude_command='claude'):\n"
    "    _log('loop_calls.log', {'system': system, 'prompt': prompt, 'model': model,\n"
    "                            'tools': tools, 'max_turns': max_turns,\n"
    "                            'max_tool_calls': max_tool_calls,\n"
    "                            'wall_seconds': wall_seconds,\n"
    "                            'repo_root': str(repo_root),\n"
    "                            'claude_command': claude_command})\n"
    "    with open(SCRIPT, encoding='utf-8') as fh:\n"
    "        steps = json.load(fh)\n"
    "    for step in steps:\n"
    "        text, is_error = execute(step['name'], step['arguments'])\n"
    "        _log('loop_steps.log', {'name': step['name'], 'arguments': step['arguments'],\n"
    "                                'text': text, 'is_error': is_error})\n"
    "    return ToolLoopResult(\n"
    "        text='done',\n"
    "        transcript=[{'role': 'user', 'content': 'p'}],\n"
    "        turns=3,\n"
    "        tool_calls=3,\n"
    "        stop='end_turn',\n"
    "        model_call_error=None,\n"
    "    )\n"
)


FIRST_SCRIPT = [
    {"name": "write_file",
     "arguments": {"path": "work/widget_maker/__init__.py", "content": "A = 1"}},
    {"name": "write_file",
     "arguments": {"path": "work/widget_maker/core.py", "content": "B = 2"}},
    {"name": "finish", "arguments": {"summary": "done"}},
]

NOTES_SCRIPT = [
    {"name": "write_file", "arguments": {"path": "work/notes.py", "content": "x = 1"}},
    {"name": "finish", "arguments": {"summary": "done"}},
]

EXPECTED_FILES = {"widget_maker/__init__.py": "A = 1", "widget_maker/core.py": "B = 2"}
TRANSCRIPT = [{"role": "user", "content": "p"}]


def setup(tmp_path, monkeypatch, script):
    repo = tmp_path / "repo"
    logs = tmp_path / "logs"
    repo.mkdir()
    logs.mkdir()
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps(script), encoding="utf-8")

    gen_dir = repo / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(
        "LOG_DIR = " + repr(str(logs)) + "\n" + GENERATOR_SOURCE_BODY, encoding="utf-8"
    )

    loop_dir = repo / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        "LOG_DIR = " + repr(str(logs)) + "\n"
        + "SCRIPT = " + repr(str(script_path)) + "\n"
        + LOOP_SOURCE_BODY,
        encoding="utf-8",
    )

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    return repo, logs


def read_log(logs, name):
    path = logs / name
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def bundle(hint_code=None):
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:h",
        "hint_code": hint_code,
    }


def test_cold_mode_candidate_is_work_files_and_written_once(tmp_path, monkeypatch):
    repo, logs = setup(tmp_path, monkeypatch, FIRST_SCRIPT)

    result = agentic_generator.generate_agentic(bundle(), "m", ["R-W-1"], repo_root=repo)

    assert dict(field(result, "files")) == EXPECTED_FILES
    assert field(result, "model_call_error") is None
    assert field(result, "mode") == "agentic"
    assert field(result, "cache_hit") is False
    assert field(result, "prompt_version") == "agent-v2"
    assert field(result, "prompt_version") == agentic_generator.AGENT_PROMPT_VERSION
    assert list(field(result, "retry_feedback")) == ["R-W-1"]
    assert field(result, "spec_bundle_hash") == "sha256:h"
    assert field(result, "turns") == 3
    assert field(result, "tool_calls") == 3
    expected_sha = "sha256:" + hashlib.sha256(
        json.dumps(TRANSCRIPT, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    assert field(result, "transcript_sha256") == expected_sha

    writes = read_log(logs, "write_files.log")
    assert len(writes) == 1, writes
    assert writes[0]["component_id"] == "comp-widget-maker"
    assert writes[0]["files"] == EXPECTED_FILES


def test_no_module_among_work_files_is_missing_module(tmp_path, monkeypatch):
    repo, logs = setup(tmp_path, monkeypatch, NOTES_SCRIPT)

    result = agentic_generator.generate_agentic(bundle(), "m", ["R-W-1"], repo_root=repo)

    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == "missing_module"
    assert read_log(logs, "write_files.log") == []


def test_hint_mode_returns_written_files_not_hint_code_and_writes_nothing(tmp_path, monkeypatch):
    repo, logs = setup(tmp_path, monkeypatch, FIRST_SCRIPT)

    result = agentic_generator.generate_agentic(
        bundle(hint_code={"x.py": "1"}), "m", ["R-W-1"], repo_root=repo
    )

    assert dict(field(result, "files")) == EXPECTED_FILES
    assert "x.py" not in dict(field(result, "files"))
    assert read_log(logs, "write_files.log") == []