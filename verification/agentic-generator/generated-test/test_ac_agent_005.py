# hotdocs-criterion: sha256:1f6c582364ec600506b25ffb160a882eaad59a6372000d9d9c819859b47f1d45
import hashlib
import json
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SOURCE_BODY = (
    "import json\n"
    "from dataclasses import dataclass, field\n"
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
    "    with open(WRITE_LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'component_id': component_id, 'files': dict(files), 'repo_root': str(repo_root)}) + '\\n')\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    with open(ASSETS_LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'component_id': component_id, 'files': dict(files), 'repo_root': str(repo_root)}) + '\\n')\n"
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


LOOP_SOURCE_BODY = (
    "import json\n"
    "from dataclasses import dataclass, field, asdict\n"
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
    "    def __getitem__(self, key):\n"
    "        return getattr(self, key)\n"
    "\n"
    "\n"
    "class ToolUseUnsupported(Exception):\n"
    "    pass\n"
    "\n"
    "\n"
    "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
    "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
    "                  claude_command='claude'):\n"
    "    with open(LOOP_LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'event': 'args', 'model': model, 'max_turns': max_turns,\n"
    "                            'max_tool_calls': max_tool_calls, 'wall_seconds': wall_seconds,\n"
    "                            'repo_root': str(repo_root), 'claude_command': claude_command}) + '\\n')\n"
    "    with open(SCRIPT_PATH, 'r', encoding='utf-8') as f:\n"
    "        script = json.load(f)\n"
    "    for step in script:\n"
    "        text, is_error = execute(step['name'], step['arguments'])\n"
    "        with open(LOOP_LOG, 'a', encoding='utf-8') as f:\n"
    "            f.write(json.dumps({'event': 'call', 'name': step['name'], 'arguments': step['arguments'],\n"
    "                                'text': text, 'is_error': bool(is_error)}) + '\\n')\n"
    "    return ToolLoopResult(text='done', transcript=[{'role': 'user', 'content': 'p'}],\n"
    "                          turns=3, tool_calls=3, stop='end_turn', model_call_error=None)\n"
)


FIRST_SCRIPT = [
    {"name": "write_file", "arguments": {"path": "work/widget_maker/__init__.py", "content": "A = 1"}},
    {"name": "write_file", "arguments": {"path": "work/widget_maker/core.py", "content": "B = 2"}},
    {"name": "finish", "arguments": {"summary": "done"}},
]

NOTES_SCRIPT = [
    {"name": "write_file", "arguments": {"path": "work/notes.py", "content": "N = 1"}},
    {"name": "finish", "arguments": {"summary": "done"}},
]


def make_repo(repo_root, script):
    repo_root.mkdir(parents=True, exist_ok=True)
    write_log = repo_root / "write_files.log"
    assets_log = repo_root / "check_assets.log"
    loop_log = repo_root / "loop.log"
    script_path = repo_root / "script.json"
    script_path.write_text(json.dumps(script), encoding="utf-8")

    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(
        "WRITE_LOG = " + repr(str(write_log)) + "\n"
        + "ASSETS_LOG = " + repr(str(assets_log)) + "\n"
        + GENERATOR_SOURCE_BODY,
        encoding="utf-8",
    )

    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        "LOOP_LOG = " + repr(str(loop_log)) + "\n"
        + "SCRIPT_PATH = " + repr(str(script_path)) + "\n"
        + LOOP_SOURCE_BODY,
        encoding="utf-8",
    )
    return write_log, loop_log


def read_lines(path):
    if not Path(path).exists():
        return []
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def expected_transcript_sha():
    transcript = [{"role": "user", "content": "p"}]
    digest = hashlib.sha256(
        json.dumps(transcript, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    return "sha256:" + digest


EXPECTED_FILES = {"widget_maker/__init__.py": "A = 1", "widget_maker/core.py": "B = 2"}


def test_cold_mode_candidate_from_work_is_written(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    repo_root = tmp_path / "repo"
    write_log, loop_log = make_repo(repo_root, FIRST_SCRIPT)
    bundle = {"component_id": "comp-widget-maker", "spec_bundle_hash": "sha256:h", "hint_code": None}

    result = agentic_generator.generate_agentic(bundle, "m", ["R-W-1"], repo_root=repo_root)

    calls = [e for e in read_lines(loop_log) if e["event"] == "call"]
    assert [c["name"] for c in calls] == ["write_file", "write_file", "finish"]
    assert all(not c["is_error"] for c in calls), calls

    assert field(result, "files") == EXPECTED_FILES
    assert field(result, "model_call_error") is None
    assert field(result, "mode") == "agentic"
    assert field(result, "cache_hit") is False
    assert field(result, "prompt_version") == "agent-v2"
    assert field(result, "retry_feedback") == ["R-W-1"]
    assert field(result, "spec_bundle_hash") == "sha256:h"
    assert field(result, "turns") == 3
    assert field(result, "tool_calls") == 3
    assert field(result, "transcript_sha256") == expected_transcript_sha()

    writes = read_lines(write_log)
    assert len(writes) == 1
    assert writes[0]["component_id"] == "comp-widget-maker"
    assert writes[0]["files"] == EXPECTED_FILES


def test_missing_module_when_only_notes_written(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    repo_root = tmp_path / "repo"
    write_log, loop_log = make_repo(repo_root, NOTES_SCRIPT)
    bundle = {"component_id": "comp-widget-maker", "spec_bundle_hash": "sha256:h", "hint_code": None}

    result = agentic_generator.generate_agentic(bundle, "m", ["R-W-1"], repo_root=repo_root)

    calls = [e for e in read_lines(loop_log) if e["event"] == "call"]
    assert [c["name"] for c in calls] == ["write_file", "finish"]
    assert all(not c["is_error"] for c in calls), calls

    error = field(result, "model_call_error")
    assert error is not None
    assert error["category"] == "missing_module"
    assert read_lines(write_log) == []


def test_hint_mode_returns_written_files_not_hint_code(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    repo_root = tmp_path / "repo"
    write_log, loop_log = make_repo(repo_root, FIRST_SCRIPT)
    bundle = {"component_id": "comp-widget-maker", "spec_bundle_hash": "sha256:h", "hint_code": {"x.py": "1"}}

    result = agentic_generator.generate_agentic(bundle, "m", ["R-W-1"], repo_root=repo_root)

    calls = [e for e in read_lines(loop_log) if e["event"] == "call"]
    assert [c["name"] for c in calls] == ["write_file", "write_file", "finish"]
    assert all(not c["is_error"] for c in calls), calls

    assert field(result, "model_call_error") is None
    assert field(result, "files") == EXPECTED_FILES
    assert field(result, "files") != {"x.py": "1"}
    assert read_lines(write_log) == []