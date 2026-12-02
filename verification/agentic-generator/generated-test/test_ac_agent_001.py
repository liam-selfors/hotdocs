# hotdocs-criterion: sha256:d7ac566373e6dc42db81ed34099b3ee9de86fead3328da518bce326e532e0d2b
import json
import os
import tempfile
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_generator_stand_in(repo_root, write_reason):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_files_log = repo_root / "write_files.log"
    check_assets_log = repo_root / "check_assets.log"
    src = (
        "import json\n"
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
        "    return " + repr(write_reason) + "\n"
        "\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
        "\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    with open(" + repr(str(write_files_log)) + ", 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(" + repr(str(check_assets_log)) + ", 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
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
    path.write_text(src)


def _write_loop_stand_in(repo_root):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    calls_log = repo_root / "loop_calls.log"
    results_log = repo_root / "loop_results.log"
    script_path = repo_root / "script.json"
    src = (
        "import json\n"
        "import os\n"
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
        "    def to_dict(self):\n"
        "        return {'text': self.text, 'transcript': self.transcript, 'turns': self.turns,\n"
        "                'tool_calls': self.tool_calls, 'stop': self.stop,\n"
        "                'model_call_error': self.model_call_error}\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(" + repr(str(calls_log)) + ", 'a') as f:\n"
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                            'tools': tools, 'max_turns': max_turns,\n"
        "                            'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds,\n"
        "                            'repo_root': str(repo_root),\n"
        "                            'claude_command': claude_command}) + '\\n')\n"
        "    steps = []\n"
        "    if os.path.exists(" + repr(str(script_path)) + "):\n"
        "        with open(" + repr(str(script_path)) + ") as f:\n"
        "            steps = json.load(f)\n"
        "    count = 0\n"
        "    for step in steps:\n"
        "        name, arguments = step[0], step[1]\n"
        "        text, is_error = execute(name, arguments)\n"
        "        count += 1\n"
        "        with open(" + repr(str(results_log)) + ", 'a') as f:\n"
        "            f.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
        "    return _Result('done', [], 1, count, 'end_turn', None)\n"
    )
    path.write_text(src)


def _bundle():
    return {"component_id": "comp-widget", "spec_bundle_hash": "sha256:x", "hint_code": None}


def _agent_dirs():
    base = Path(tempfile.gettempdir())
    return [p for p in base.iterdir() if p.is_dir() and p.name.startswith("hotdocs-agent-")]


def test_sealed_refusal_returns_before_sandbox_or_loop(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    fresh_tmp = tmp_path / "systmp"
    fresh_tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(fresh_tmp))
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    _write_generator_stand_in(repo_root, "sealed-component")
    _write_loop_stand_in(repo_root)

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    assert field(result, "refused") == "sealed-component"
    assert field(result, "mode") == "agentic"
    assert field(result, "turns") == 0
    assert not (repo_root / "loop_calls.log").exists()
    assert Path(tempfile.gettempdir()) == fresh_tmp
    assert _agent_dirs() == []


def test_environment_failure_returns_before_loop(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    fresh_tmp = tmp_path / "systmp"
    fresh_tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(fresh_tmp))
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    _write_generator_stand_in(repo_root, None)
    _write_loop_stand_in(repo_root)
    (repo_root / "NO_ENV").write_text("")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "fake needs fakeprog >= 2",
    }
    assert field(result, "turns") == 0
    assert not (repo_root / "loop_calls.log").exists()