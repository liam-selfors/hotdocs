# hotdocs-criterion: sha256:afa58b85b1440c9b5b0fe1deaf802010df2edd3d8f4b77328d78fbbdc3e9ea35
import json
from pathlib import Path

import pytest

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_generator_stand_in(repo_root, log_dir):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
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
        "    return None\n"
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
        "    if os.path.exists(" + repr(no_env) + "):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    path.write_text(src)
    return Path(write_log)


def _write_loop_stand_in(repo_root, log_dir, script_path):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    args_log = str(log_dir / "loop_args.log")
    calls_log = str(log_dir / "loop_calls.log")
    src = (
        "import json\n"
        "from dataclasses import dataclass, asdict\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class ToolLoopResult:\n"
        "    text: str\n"
        "    transcript: list\n"
        "    turns: int\n"
        "    tool_calls: int\n"
        "    stop: str\n"
        "    model_call_error: object\n"
        "\n"
        "    def to_dict(self):\n"
        "        return asdict(self)\n"
        "\n"
        "\n"
        "class ToolUseUnsupported(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(" + repr(args_log) + ", 'a') as fh:\n"
        "        fh.write(json.dumps({'model': model, 'tools': [t.get('name') for t in tools],\n"
        "                             'max_turns': max_turns, 'max_tool_calls': max_tool_calls}) + '\\n')\n"
        "    with open(" + repr(str(script_path)) + ") as fh:\n"
        "        script = json.load(fh)\n"
        "    count = 0\n"
        "    for step in script['steps']:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        count += 1\n"
        "        with open(" + repr(calls_log) + ", 'a') as fh:\n"
        "            fh.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')\n"
        "    return ToolLoopResult(\n"
        "        text='',\n"
        "        transcript=[],\n"
        "        turns=1,\n"
        "        tool_calls=count,\n"
        "        stop=script['stop'],\n"
        "        model_call_error=script['model_call_error'],\n"
        "    )\n"
    )
    path.write_text(src)
    return Path(calls_log)


@pytest.mark.parametrize(
    "stop, category",
    [
        ("budget_exhausted", "agent_budget_exhausted"),
        ("end_turn", "agent_unfinished"),
        ("error", "rate_limit"),
    ],
)
def test_ac_agent_006_no_finish_writes_nothing(tmp_path, monkeypatch, stop, category):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()

    model_call_error = None
    if stop == "error":
        model_call_error = {"category": "rate_limit", "message": "m"}

    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps({
        "steps": [
            {
                "name": "write_file",
                "arguments": {"path": "work/widget.py", "content": "def widget():\n    return 1\n"},
            },
        ],
        "stop": stop,
        "model_call_error": model_call_error,
    }))

    write_log = _write_generator_stand_in(repo_root, log_dir)
    calls_log = _write_loop_stand_in(repo_root, log_dir, script_path)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    result = agentic_generator.generate_agentic(
        bundle, "anthropic:claude-sonnet-5", repo_root=repo_root
    )

    # The loop stand-in actually ran its script.
    assert calls_log.is_file()
    assert calls_log.read_text().strip() != ""

    files = field(result, "files")
    assert not files
    assert files == {}

    assert (not write_log.exists()) or write_log.read_text().strip() == ""

    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == category