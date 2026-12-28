# hotdocs-criterion: sha256:fd2e18f63cbd2160c3cf5aeed31123b6f7383cddfa39ed9897f64032a63b0a74
import json
import os
import tempfile
from pathlib import Path

import pytest

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _agent_dirs():
    base = tempfile.gettempdir()
    found = set()
    for name in os.listdir(base):
        if name.startswith("hotdocs-agent-") and os.path.isdir(os.path.join(base, name)):
            found.add(name)
    return found


def _write_generator_stand_in(repo_root, logs):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "import dataclasses\n"
        "import json\n"
        "import os\n"
        "from pathlib import Path\n"
        "\n"
        "WRITE_LOG = " + repr(str(logs / "write_files.log")) + "\n"
        "ASSETS_LOG = " + repr(str(logs / "check_assets.log")) + "\n"
        "\n"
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
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    with open(WRITE_LOG, 'a') as f:\n"
        "        f.write(json.dumps({'component_id': component_id, 'files': files,\n"
        "                            'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a') as f:\n"
        "        f.write(json.dumps({'component_id': component_id, 'files': files,\n"
        "                            'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
        "    for content in files.values():\n"
        "        if 'bad' in content:\n"
        "            return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    path.write_text(src)


def _write_loop_stand_in(repo_root, logs, script_path):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "\n"
        "LOOP_LOG = " + repr(str(logs / "loop.log")) + "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(LOOP_LOG, 'a') as f:\n"
        "        f.write(json.dumps({'event': 'args', 'model': model,\n"
        "                            'tools': [t['name'] for t in tools],\n"
        "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls}) + '\\n')\n"
        "    with open(SCRIPT) as f:\n"
        "        steps = json.load(f)\n"
        "    for step in steps:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        with open(LOOP_LOG, 'a') as f:\n"
        "            f.write(json.dumps({'event': 'call', 'name': step['name'],\n"
        "                                'arguments': step['arguments'], 'text': text,\n"
        "                                'is_error': bool(is_error)}) + '\\n')\n"
        "    raise RuntimeError('boom')\n"
    )
    path.write_text(src)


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

    with pytest.raises(RuntimeError, match="boom"):
        agentic_generator.generate_agentic(bundle, "claude-sonnet-5", repo_root=repo_root)

    after = _agent_dirs()

    # The loop stand-in really ran and its write landed in a sandbox.
    loop_log = logs / "loop.log"
    assert loop_log.exists(), "loop stand-in was never called"
    entries = [json.loads(line) for line in loop_log.read_text().splitlines() if line.strip()]
    calls = [e for e in entries if e["event"] == "call"]
    assert len(calls) == 1
    assert calls[0]["name"] == "write_file"
    assert calls[0]["text"] == "wrote work/a.py"
    assert calls[0]["is_error"] is False

    leftover = sorted(after - before)
    assert leftover == [], "sandbox directories left behind: " + repr(leftover)