# hotdocs-criterion: sha256:057c63603da9fc17d50f595d884bf0804064aed2e44c88086d6a1089f56cdd62
import json
import os
import tempfile
from pathlib import Path

import pytest

import agentic_generator


def _agent_dirs():
    base = Path(tempfile.gettempdir())
    return {
        p.name
        for p in base.iterdir()
        if p.name.startswith("hotdocs-agent-") and p.is_dir()
    }


def _write_generator_stand_in(repo_root, logs):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "import json",
        "import dataclasses",
        "from pathlib import Path",
        "",
        "WRITE_LOG = " + repr(str(logs / "write_files.log")),
        "ASSETS_LOG = " + repr(str(logs / "check_assets.log")),
        "",
        "@dataclasses.dataclass",
        "class GenerationResult:",
        "    component_id: str = " + repr(""),
        "    spec_bundle_hash: str = " + repr(""),
        "    model: str = " + repr(""),
        "    prompt_version: str = " + repr(""),
        "    cache_hit: bool = False",
        "    files: dict = dataclasses.field(default_factory=dict)",
        "    model_call_error: object = None",
        "    refused: object = None",
        "    retry_feedback: object = None",
        "    mode: str = " + repr("single"),
        "    transcript_sha256: object = None",
        "    turns: int = 1",
        "    tool_calls: int = 0",
        "    isolation: object = None",
        "",
        "def check_write_allowed(bundle, repo_root=None):",
        "    return None",
        "",
        "def render_prompt_sections(bundle, retry_feedback=None):",
        "    return [(" + repr("Spec") + ", " + repr("SPEC TEXT") + "), ("
        + repr("Component interface") + ", " + repr("IFACE TEXT") + ")]",
        "",
        "def write_files(component_id, files, repo_root=None):",
        "    with open(WRITE_LOG, 'a') as f:",
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')",
        "",
        "def check_assets(component_id, files, repo_root=None):",
        "    with open(ASSETS_LOG, 'a') as f:",
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')",
        "    for content in files.values():",
        "        if 'bad' in content:",
        "            return ('malformed_layout', ['static/app.txt: bad'])",
        "    return (None, [])",
        "",
        "def check_asset_environment(component_id, repo_root=None):",
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():",
        "        return ('environment', ['fake needs fakeprog >= 2'])",
        "    return (None, [])",
        "",
    ]
    path.write_text("\n".join(lines))


def _write_loop_stand_in(repo_root, logs, script_path):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "import json",
        "",
        "ARGS_LOG = " + repr(str(logs / "loop_args.log")),
        "STEPS_LOG = " + repr(str(logs / "loop_steps.log")),
        "SCRIPT = " + repr(str(script_path)),
        "",
        "class ToolUseUnsupported(Exception):",
        "    pass",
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
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,",
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,",
        "                  claude_command='claude'):",
        "    with open(ARGS_LOG, 'a') as f:",
        "        f.write(json.dumps([model, [t['name'] for t in tools], max_turns,",
        "                            max_tool_calls, wall_seconds, claude_command]) + '\\n')",
        "    with open(SCRIPT) as f:",
        "        script = json.load(f)",
        "    for step in script:",
        "        text, is_error = execute(step['name'], step['arguments'])",
        "        with open(STEPS_LOG, 'a') as f:",
        "            f.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')",
        "    raise RuntimeError('boom')",
        "",
    ]
    path.write_text("\n".join(lines))


def test_ac_agent_007_sandbox_removed_when_loop_raises(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps([
        {"name": "write_file", "arguments": {"path": "work/a.py", "content": "x = 1\n"}},
    ]))

    _write_generator_stand_in(repo_root, logs)
    _write_loop_stand_in(repo_root, logs, script_path)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    before = _agent_dirs()

    with pytest.raises(RuntimeError) as excinfo:
        agentic_generator.generate_agentic(
            bundle, "anthropic:claude-sonnet-5", repo_root=repo_root,
        )
    assert "boom" in str(excinfo.value)

    # The loop stand-in really ran and the write landed in a live sandbox.
    steps_log = logs / "loop_steps.log"
    assert steps_log.is_file(), "loop stand-in never ran"
    steps = [json.loads(line) for line in steps_log.read_text().splitlines() if line.strip()]
    assert len(steps) == 1
    name, arguments, text, is_error = steps[0]
    assert name == "write_file"
    assert arguments == {"path": "work/a.py", "content": "x = 1\n"}
    assert text == "wrote work/a.py"
    assert is_error is False

    after = _agent_dirs()
    leftover = after - before
    assert leftover == set(), "sandbox directories left behind: " + repr(sorted(leftover))