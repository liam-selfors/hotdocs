# hotdocs-criterion: sha256:d3472d700bcdd3d57aed6dbc01f427efc1579d2e9a0c29ead699c109a42be7f1
import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def agent_dirs():
    root = tempfile.gettempdir()
    found = set()
    for name in os.listdir(root):
        if name.startswith("hotdocs-agent-") and os.path.isdir(os.path.join(root, name)):
            found.add(name)
    return found


def write_generator_stand_in(repo_root, log_dir):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_log = str(log_dir / "write_files.log")
    assets_log = str(log_dir / "check_assets.log")
    source = (
        "import json\n"
        "import dataclasses\n"
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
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
        "    with open(" + repr(write_log) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id, 'files': files,\n"
        "                             'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(" + repr(assets_log) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'component_id': component_id, 'files': files,\n"
        "                             'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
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
    path.write_text(source, encoding="utf-8")


def write_loop_stand_in(repo_root, log_dir, script_path):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    args_log = str(log_dir / "loop_args.log")
    steps_log = str(log_dir / "loop_steps.log")
    source = (
        "import json\n"
        "\n"
        "\n"
        "class ToolUseUnsupported(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class _Result:\n"
        "    def __init__(self, text, transcript, turns, tool_calls, stop, model_call_error):\n"
        "        self.text = text\n"
        "        self.transcript = transcript\n"
        "        self.turns = turns\n"
        "        self.tool_calls = tool_calls\n"
        "        self.stop = stop\n"
        "        self.model_call_error = model_call_error\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(" + repr(args_log) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                             'tools': tools, 'max_turns': max_turns,\n"
        "                             'max_tool_calls': max_tool_calls,\n"
        "                             'wall_seconds': wall_seconds,\n"
        "                             'repo_root': None if repo_root is None else str(repo_root),\n"
        "                             'claude_command': claude_command}) + '\\n')\n"
        "    with open(" + repr(str(script_path)) + ", 'r', encoding='utf-8') as fh:\n"
        "        script = json.load(fh)\n"
        "    calls = 0\n"
        "    for step in script:\n"
        "        if step.get('raise') is not None:\n"
        "            raise RuntimeError(step['raise'])\n"
        "        name = step['name']\n"
        "        arguments = step['arguments']\n"
        "        calls += 1\n"
        "        text, is_error = execute(name, arguments)\n"
        "        with open(" + repr(steps_log) + ", 'a', encoding='utf-8') as fh:\n"
        "            fh.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
        "    return _Result('done', [], 1, calls, 'end_turn', None)\n"
    )
    path.write_text(source, encoding="utf-8")


def test_ac_agent_007_sandbox_removed_when_loop_raises(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    script_path = tmp_path / "script.json"
    script = [
        {"name": "write_file", "arguments": {"path": "work/a.py", "content": "x = 1\n"}},
        {"raise": "boom"},
    ]
    script_path.write_text(json.dumps(script), encoding="utf-8")

    write_generator_stand_in(repo_root, log_dir)
    write_loop_stand_in(repo_root, log_dir, script_path)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }

    before = agent_dirs()

    with pytest.raises(RuntimeError) as excinfo:
        agentic_generator.generate_agentic(bundle, "claude-sonnet-5", repo_root=repo_root)

    after = agent_dirs()

    assert str(excinfo.value) == "boom"

    # The loop stand-in really ran and its write_file call reached the sandbox.
    steps_log = log_dir / "loop_steps.log"
    assert steps_log.is_file()
    steps = [json.loads(line) for line in steps_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(steps) == 1
    assert steps[0][0] == "write_file"
    assert steps[0][2] == "wrote work/a.py"
    assert steps[0][3] is False

    new_dirs = after - before
    assert new_dirs == set(), "sandbox directories left behind: " + repr(sorted(new_dirs))