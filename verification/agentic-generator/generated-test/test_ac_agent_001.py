# hotdocs-criterion: sha256:74c7d804058f93a1bdf432cb1660d04d93d9f9758e7e136cfa26022624c7f796
import os
import tempfile
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_generator_stand_in(repo_root, write_reason, log_dir):
    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True, exist_ok=True)
    write_log = str(log_dir / "write_files.log")
    assets_log = str(log_dir / "check_assets.log")
    src = (
        "import dataclasses\n"
        "import json\n"
        "from pathlib import Path\n"
        "\n"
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
        "    with open(" + repr(write_log) + ", 'a') as fh:\n"
        "        fh.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(" + repr(assets_log) + ", 'a') as fh:\n"
        "        fh.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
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
    (gen_dir / "generator.py").write_text(src)


def _write_loop_stand_in(repo_root, log_dir):
    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True, exist_ok=True)
    calls_log = str(log_dir / "loop_calls.log")
    script_path = str(log_dir / "script.json")
    results_log = str(log_dir / "loop_results.log")
    src = (
        "import dataclasses\n"
        "import json\n"
        "import os\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class ToolLoopResult:\n"
        "    text: str = ''\n"
        "    transcript: list = dataclasses.field(default_factory=list)\n"
        "    turns: int = 0\n"
        "    tool_calls: int = 0\n"
        "    stop: str = 'end_turn'\n"
        "    model_call_error: object = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return dataclasses.asdict(self)\n"
        "\n"
        "\n"
        "class ToolUseUnsupported(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(" + repr(calls_log) + ", 'a') as fh:\n"
        "        fh.write(json.dumps({'model': model, 'max_turns': max_turns,\n"
        "                             'max_tool_calls': max_tool_calls}) + '\\n')\n"
        "    steps = []\n"
        "    if os.path.exists(" + repr(script_path) + "):\n"
        "        with open(" + repr(script_path) + ") as fh:\n"
        "            steps = json.load(fh)\n"
        "    count = 0\n"
        "    for step in steps:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        count += 1\n"
        "        with open(" + repr(results_log) + ", 'a') as fh:\n"
        "            fh.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')\n"
        "    return ToolLoopResult(text='done', transcript=[], turns=1, tool_calls=count,\n"
        "                          stop='end_turn', model_call_error=None)\n"
        "\n"
        "\n"
        "def serve_mcp(socket_path, tools_path):\n"
        "    return 0\n"
    )
    (loop_dir / "llm_tool_endpoint.py").write_text(src)


def _setup(tmp_path, monkeypatch, write_reason):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    own_tmp = tmp_path / "systmp"
    own_tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(own_tmp))
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    _write_generator_stand_in(repo_root, write_reason, log_dir)
    _write_loop_stand_in(repo_root, log_dir)
    return repo_root, log_dir


def _bundle():
    return {"component_id": "comp-widget", "spec_bundle_hash": "sha256:x", "hint_code": None}


def _agent_dirs():
    base = tempfile.gettempdir()
    return [n for n in os.listdir(base) if n.startswith("hotdocs-agent-")]


def test_sealed_component_refusal(tmp_path, monkeypatch):
    repo_root, log_dir = _setup(tmp_path, monkeypatch, "sealed-component")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    assert field(result, "refused") == "sealed-component"
    assert field(result, "mode") == "agentic"
    assert field(result, "turns") == 0
    assert field(result, "tool_calls") == 0
    assert not (log_dir / "loop_calls.log").exists()
    assert _agent_dirs() == []


def test_asset_environment_failure(tmp_path, monkeypatch):
    repo_root, log_dir = _setup(tmp_path, monkeypatch, None)
    (repo_root / "NO_ENV").write_text("")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "fake needs fakeprog >= 2",
    }
    assert field(result, "turns") == 0
    assert field(result, "tool_calls") == 0
    assert field(result, "mode") == "agentic"
    assert not (log_dir / "loop_calls.log").exists()