# hotdocs-criterion: sha256:3c6a2a1f433a9da3adc00156ed17202f81dcbc01c9295f01baad50581122a0cf
import os
import tempfile
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def agent_dirs():
    base = Path(tempfile.gettempdir())
    try:
        return {p.name for p in base.iterdir() if p.name.startswith("hotdocs-agent-") and p.is_dir()}
    except OSError:
        return set()


def write_generator_stand_in(repo_root, refusal):
    log_dir = repo_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    write_log = str(log_dir / "write_files.log")
    assets_log = str(log_dir / "check_assets.log")
    no_env = str(repo_root / "NO_ENV")
    src = (
        "import json\n"
        "import os\n"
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
        "    return " + repr(refusal) + "\n"
        "\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
        "\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    with open(" + repr(write_log) + ", 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(" + repr(assets_log) + ", 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "    for content in files.values():\n"
        "        if 'bad' in content:\n"
        "            return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if os.path.exists(" + repr(no_env) + "):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    d = repo_root / "gen" / "generator"
    d.mkdir(parents=True, exist_ok=True)
    (d / "generator.py").write_text(src)


def write_loop_stand_in(repo_root):
    log_dir = repo_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    loop_log = log_dir / "loop.log"
    script = repo_root / "script.json"
    script.write_text("[]")
    src = (
        "import json\n"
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
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40, max_tool_calls=120,\n"
        "                  wall_seconds=1800.0, repo_root=None, claude_command='claude'):\n"
        "    with open(" + repr(str(loop_log)) + ", 'a') as f:\n"
        "        f.write(json.dumps({'called': True, 'model': model}) + '\\n')\n"
        "    with open(" + repr(str(script)) + ") as f:\n"
        "        steps = json.load(f)\n"
        "    calls = 0\n"
        "    for step in steps:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        calls += 1\n"
        "        with open(" + repr(str(loop_log)) + ", 'a') as f:\n"
        "            f.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')\n"
        "    return _Result('done', [], 1, calls, 'end_turn', None)\n"
    )
    d = repo_root / "gen" / "llm-tool-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    (d / "llm_tool_endpoint.py").write_text(src)
    return loop_log


def loop_called(loop_log):
    return loop_log.exists() and loop_log.read_text().strip() != ""


BUNDLE = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:x", "hint_code": None}


def test_refusal_returns_before_sandbox_or_loop(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_generator_stand_in(repo_root, "sealed-component")
    loop_log = write_loop_stand_in(repo_root)
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    before = agent_dirs()
    result = agentic_generator.generate_agentic(dict(BUNDLE), "m", repo_root=repo_root)
    after = agent_dirs()

    assert field(result, "refused") == "sealed-component"
    assert field(result, "mode") == "agentic"
    assert field(result, "turns") == 0
    assert not loop_called(loop_log), "run_tool_loop was called"
    assert after - before == set(), "a hotdocs-agent- directory was created: " + repr(sorted(after - before))


def test_asset_environment_failure_returns_before_loop(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_generator_stand_in(repo_root, None)
    loop_log = write_loop_stand_in(repo_root)
    (repo_root / "NO_ENV").write_text("")
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    result = agentic_generator.generate_agentic(dict(BUNDLE), "m", repo_root=repo_root)

    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "fake needs fakeprog >= 2",
    }
    assert field(result, "turns") == 0
    assert not loop_called(loop_log), "run_tool_loop was called"