# hotdocs-criterion: sha256:31b195e2395dd200860a4339f42f17fc7e29ad69aeb4c7308f1642d2d919966c
import json
import sys
from pathlib import Path

import pytest

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_generator_stand_in(repo_root, write_log, assets_log):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "import json",
        "from dataclasses import dataclass, field",
        "from pathlib import Path",
        "",
        "WRITE_LOG = " + repr(str(write_log)),
        "ASSETS_LOG = " + repr(str(assets_log)),
        "",
        "",
        "@dataclass",
        "class GenerationResult:",
        "    component_id: str = ''",
        "    spec_bundle_hash: str = ''",
        "    model: str = ''",
        "    prompt_version: str = ''",
        "    cache_hit: bool = False",
        "    files: dict = field(default_factory=dict)",
        "    model_call_error: object = None",
        "    refused: object = None",
        "    retry_feedback: object = None",
        "    mode: str = 'single'",
        "    transcript_sha256: object = None",
        "    turns: int = 1",
        "    tool_calls: int = 0",
        "    isolation: object = None",
        "",
        "",
        "def check_write_allowed(bundle, repo_root=None):",
        "    return None",
        "",
        "",
        "def render_prompt_sections(bundle, retry_feedback=None):",
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]",
        "",
        "",
        "def write_files(component_id, files, repo_root=None):",
        "    with open(WRITE_LOG, 'a') as handle:",
        "        handle.write(json.dumps({'component_id': component_id, 'files': files, 'repo_root': str(repo_root)}) + '\\n')",
        "",
        "",
        "def check_assets(component_id, files, repo_root=None):",
        "    with open(ASSETS_LOG, 'a') as handle:",
        "        handle.write(json.dumps({'component_id': component_id, 'files': files, 'repo_root': str(repo_root)}) + '\\n')",
        "    for content in files.values():",
        "        if 'bad' in content:",
        "            return ('malformed_layout', ['static/app.txt: bad'])",
        "    return (None, [])",
        "",
        "",
        "def check_asset_environment(component_id, repo_root=None):",
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():",
        "        return ('environment', ['fake needs fakeprog >= 2'])",
        "    return (None, [])",
        "",
    ]
    path.write_text("\n".join(lines))


def write_loop_stand_in(repo_root, config_path, loop_log):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "import json",
        "from pathlib import Path",
        "",
        "CONFIG = " + repr(str(config_path)),
        "LOG = " + repr(str(loop_log)),
        "",
        "",
        "class ToolUseUnsupported(Exception):",
        "    pass",
        "",
        "",
        "class ToolLoopResult:",
        "    def __init__(self, text, transcript, turns, tool_calls, stop, model_call_error):",
        "        self.text = text",
        "        self.transcript = transcript",
        "        self.turns = turns",
        "        self.tool_calls = tool_calls",
        "        self.stop = stop",
        "        self.model_call_error = model_call_error",
        "",
        "    def to_dict(self):",
        "        return {'text': self.text, 'transcript': self.transcript, 'turns': self.turns,",
        "                'tool_calls': self.tool_calls, 'stop': self.stop,",
        "                'model_call_error': self.model_call_error}",
        "",
        "",
        "def _log(entry):",
        "    with open(LOG, 'a') as handle:",
        "        handle.write(json.dumps(entry) + '\\n')",
        "",
        "",
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40, max_tool_calls=120,",
        "                  wall_seconds=1800.0, repo_root=None, claude_command='claude'):",
        "    config = json.loads(Path(CONFIG).read_text())",
        "    _log({'event': 'args', 'model': model, 'tools': [t['name'] for t in tools],",
        "          'max_turns': max_turns, 'max_tool_calls': max_tool_calls,",
        "          'wall_seconds': wall_seconds, 'claude_command': claude_command})",
        "    count = 0",
        "    for step in config['script']:",
        "        text, is_error = execute(step['name'], step['arguments'])",
        "        count += 1",
        "        _log({'event': 'step', 'name': step['name'], 'arguments': step['arguments'],",
        "              'text': text, 'is_error': is_error})",
        "    return ToolLoopResult('', [], count, count, config['stop'], config['model_call_error'])",
        "",
    ]
    path.write_text("\n".join(lines))


def read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


@pytest.mark.parametrize(
    "stop, category",
    [
        ("budget_exhausted", "agent_budget_exhausted"),
        ("end_turn", "agent_unfinished"),
        ("error", "rate_limit"),
    ],
)
def test_ac_agent_006(tmp_path, monkeypatch, stop, category):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    write_log = logs / "write_files.log"
    assets_log = logs / "check_assets.log"
    loop_log = logs / "loop.log"
    config_path = logs / "script.json"

    loop_error = {"category": "rate_limit", "message": "m"} if stop == "error" else None
    config = {
        "script": [
            {
                "name": "write_file",
                "arguments": {"path": "work/widget.py", "content": "VALUE = 1\n"},
            }
        ],
        "stop": stop,
        "model_call_error": loop_error,
    }
    config_path.write_text(json.dumps(config))

    write_generator_stand_in(repo_root, write_log, assets_log)
    write_loop_stand_in(repo_root, config_path, loop_log)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }

    result = agentic_generator.generate_agentic(
        bundle, "anthropic:claude-sonnet-5", repo_root=repo_root
    )

    # The loop stand-in ran its script: the write itself succeeded.
    steps = [entry for entry in read_log(loop_log) if entry["event"] == "step"]
    assert len(steps) == 1
    assert steps[0]["name"] == "write_file"
    assert steps[0]["is_error"] is False

    # Then: files is empty.
    assert field(result, "files") == {}

    # Then: write_files was never called.
    assert read_log(write_log) == []

    # Then: model_call_error's category is <category>.
    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == category
    message = field(error, "message")
    assert isinstance(message, str) and message != ""
    if stop == "error":
        assert error == {"category": "rate_limit", "message": "m"}