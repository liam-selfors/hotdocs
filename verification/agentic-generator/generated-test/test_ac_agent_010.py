# hotdocs-criterion: sha256:13c7efe05df873149c2c73432874a3dd8f310b64669085780dc974a9f4dd2e1b
import json
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_TEMPLATE_HEAD = (
    "import json\n"
    "from dataclasses import dataclass, field\n"
    "from pathlib import Path\n"
    "\n"
)

GENERATOR_TEMPLATE_BODY = (
    "\n"
    "def _log(name, record):\n"
    "    with open(str(Path(LOG_DIR) / name), 'a', encoding='utf-8') as fh:\n"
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
    "                             'repo_root': None if repo_root is None else str(repo_root)})\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _log('check_assets.log', {'component_id': component_id, 'files': dict(files),\n"
    "                              'repo_root': None if repo_root is None else str(repo_root)})\n"
    "    if any('bad' in content for content in files.values()):\n"
    "        return ('malformed_layout', ['static/app.txt: bad'])\n"
    "    return (None, [])\n"
    "\n"
    "\n"
    "def check_asset_environment(component_id, repo_root=None):\n"
    "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
    "        return ('environment', ['fake needs fakeprog >= 2'])\n"
    "    return (None, [])\n"
)

LOOP_TEMPLATE_HEAD = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
)

LOOP_TEMPLATE_BODY = (
    "\n"
    "def _log(name, record):\n"
    "    with open(str(Path(LOG_DIR) / name), 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(record, default=str) + '\\n')\n"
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
    "    _log('loop_args.log', {'model': model,\n"
    "                           'tools': [t.get('name') for t in tools],\n"
    "                           'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
    "                           'wall_seconds': wall_seconds,\n"
    "                           'repo_root': None if repo_root is None else str(repo_root),\n"
    "                           'claude_command': claude_command})\n"
    "    with open(SCRIPT_PATH, encoding='utf-8') as fh:\n"
    "        steps = json.load(fh)\n"
    "    transcript = [{'role': 'user', 'content': prompt}]\n"
    "    calls = 0\n"
    "    for step in steps:\n"
    "        text, is_error = execute(step['name'], step['arguments'])\n"
    "        calls += 1\n"
    "        _log('loop_calls.log', [step['name'], step['arguments'], text, is_error])\n"
    "        transcript.append({'role': 'assistant', 'content': [{'type': 'tool_use',\n"
    "                           'name': step['name'], 'input': step['arguments']}]})\n"
    "        transcript.append({'role': 'user', 'content': [{'type': 'tool_result',\n"
    "                           'content': text, 'is_error': is_error}]})\n"
    "    return ToolLoopResult(text='done', transcript=transcript, turns=len(steps) + 1,\n"
    "                          tool_calls=calls, stop='end_turn', model_call_error=None)\n"
)


def _setup(tmp_path, app_content):
    repo_root = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    log_dir.mkdir(parents=True)

    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(
        GENERATOR_TEMPLATE_HEAD + "LOG_DIR = " + repr(str(log_dir)) + "\n" + GENERATOR_TEMPLATE_BODY,
        encoding="utf-8",
    )

    script_path = tmp_path / "script.json"
    script = [
        {"name": "write_file", "arguments": {"path": "work/widget_maker.py", "content": "A = 1"}},
        {"name": "write_file", "arguments": {"path": "work/static/app.txt", "content": app_content}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path.write_text(json.dumps(script), encoding="utf-8")

    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        LOOP_TEMPLATE_HEAD
        + "LOG_DIR = " + repr(str(log_dir)) + "\n"
        + "SCRIPT_PATH = " + repr(str(script_path)) + "\n"
        + LOOP_TEMPLATE_BODY,
        encoding="utf-8",
    )
    return repo_root, log_dir


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def _same_path(a, b):
    return Path(a).resolve() == Path(b).resolve()


def test_check_assets_failure_is_model_call_error_and_nothing_written(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    repo_root, log_dir = _setup(tmp_path, "bad")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    calls = _read_log(log_dir / "loop_calls.log")
    assert [c[0] for c in calls] == ["write_file", "write_file", "finish"]
    assert all(c[3] is False for c in calls), calls

    assert field(result, "model_call_error") == {
        "category": "malformed_layout",
        "message": "static/app.txt: bad",
    }
    assert field(result, "files") == {}
    assert field(result, "mode") == "agentic"

    assert _read_log(log_dir / "write_files.log") == []

    checks = _read_log(log_dir / "check_assets.log")
    assert len(checks) == 1, checks
    assert checks[0]["component_id"] == "comp-widget-maker"
    assert checks[0]["files"] == {"widget_maker.py": "A = 1", "static/app.txt": "bad"}
    assert checks[0]["repo_root"] is not None
    assert _same_path(checks[0]["repo_root"], repo_root)


def test_passing_check_assets_returns_and_writes_candidate(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    repo_root, log_dir = _setup(tmp_path, "ok")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    expected = {"widget_maker.py": "A = 1", "static/app.txt": "ok"}
    assert field(result, "model_call_error") is None
    assert field(result, "files") == expected
    assert field(result, "mode") == "agentic"

    writes = _read_log(log_dir / "write_files.log")
    assert len(writes) == 1, writes
    assert writes[0]["component_id"] == "comp-widget-maker"
    assert writes[0]["files"] == expected
    assert writes[0]["repo_root"] is not None
    assert _same_path(writes[0]["repo_root"], repo_root)