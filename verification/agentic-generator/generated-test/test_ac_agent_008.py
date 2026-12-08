# hotdocs-criterion: sha256:447ca68036dec6866693594fa2c3bea0b805691ad49072f5a5c883b87fdd521e
import json
import sys
from pathlib import Path

import agentic_generator


CANARY = "CANARY-7f3a"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _generator_source(logs):
    return (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "\n"
        "WRITE_LOG = " + repr(str(logs / "write_files.log")) + "\n"
        "ASSETS_LOG = " + repr(str(logs / "check_assets.log")) + "\n"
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
        "    with open(WRITE_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([component_id, files, None if repo_root is None else str(repo_root)]) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([component_id, files, None if repo_root is None else str(repo_root)]) + '\\n')\n"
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


def _loop_source(logs, script_path):
    return (
        "import json\n"
        "from dataclasses import dataclass, field, asdict\n"
        "\n"
        "CALLS_LOG = " + repr(str(logs / "loop_calls.log")) + "\n"
        "RESULTS_LOG = " + repr(str(logs / "tool_results.log")) + "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class ToolLoopResult:\n"
        "    text: str = ''\n"
        "    transcript: list = field(default_factory=list)\n"
        "    turns: int = 1\n"
        "    tool_calls: int = 0\n"
        "    stop: str = 'end_turn'\n"
        "    model_call_error: object = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return asdict(self)\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(CALLS_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                             'tools': tools, 'max_turns': max_turns,\n"
        "                             'max_tool_calls': max_tool_calls,\n"
        "                             'wall_seconds': wall_seconds,\n"
        "                             'repo_root': None if repo_root is None else str(repo_root),\n"
        "                             'claude_command': claude_command}, default=str) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as fh:\n"
        "        steps = json.load(fh)\n"
        "    count = [0]\n"
        "    listed = []\n"
        "\n"
        "    def call(name, arguments):\n"
        "        count[0] += 1\n"
        "        text, is_error = execute(name, arguments)\n"
        "        with open(RESULTS_LOG, 'a', encoding='utf-8') as fh:\n"
        "            fh.write(json.dumps([name, arguments, text, is_error], default=str) + '\\n')\n"
        "        return text, is_error\n"
        "\n"
        "    for step in steps:\n"
        "        if step['name'] == '__read_listed__':\n"
        "            for path in list(listed):\n"
        "                call('read_file', {'path': path})\n"
        "            continue\n"
        "        text, is_error = call(step['name'], dict(step['arguments']))\n"
        "        if step['name'] == 'list_files' and not is_error and isinstance(text, str):\n"
        "            for line in text.split('\\n'):\n"
        "                if line:\n"
        "                    listed.append(line)\n"
        "    return ToolLoopResult(text='done', transcript=[], turns=1,\n"
        "                          tool_calls=count[0], stop='end_turn',\n"
        "                          model_call_error=None)\n"
    )


def test_ac_agent_008_no_repository_text_reaches_model(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    repo_root.mkdir()

    acceptance_file = repo_root / "specs" / "components" / "widget" / "acceptance" / "AC-W-1.md"
    _write(acceptance_file, "# AC-W-1\n\nSecret criterion text " + CANARY + "\n")
    _write(
        repo_root / "verification" / "widget" / "test_w.py",
        "# " + CANARY + "\ndef test_w():\n    assert '" + CANARY + "'\n",
    )

    _write(repo_root / "gen" / "generator" / "generator.py", _generator_source(logs))

    script_path = tmp_path / "script.json"
    script = [
        {"name": "list_files", "arguments": {"path": "bundle"}},
        {"name": "list_files", "arguments": {"path": "work"}},
        {"name": "list_files", "arguments": {"path": "scratch"}},
        {"name": "__read_listed__"},
        {"name": "read_file", "arguments": {"path": "../specs/components/widget/acceptance/AC-W-1.md"}},
        {"name": "read_file", "arguments": {"path": "bundle/../../verification/widget/test_w.py"}},
        {"name": "read_file", "arguments": {"path": str(acceptance_file)}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path.write_text(json.dumps(script), encoding="utf-8")
    _write(
        repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py",
        _loop_source(logs, script_path),
    )

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(bundle, "m", repo_root=repo_root)

    calls_log = logs / "loop_calls.log"
    assert calls_log.is_file(), "the loop stand-in was never called"
    calls = [json.loads(line) for line in calls_log.read_text(encoding="utf-8").splitlines() if line]
    assert calls, "the loop stand-in recorded no call"
    for call in calls:
        assert CANARY not in call["system"]
        assert CANARY not in call["prompt"]

    results_log = logs / "tool_results.log"
    assert results_log.is_file(), "no tool result was recorded"
    results = [json.loads(line) for line in results_log.read_text(encoding="utf-8").splitlines() if line]

    # The script actually ran, including every escape attempt.
    read_paths = [r[1].get("path") for r in results if r[0] == "read_file"]
    assert "../specs/components/widget/acceptance/AC-W-1.md" in read_paths
    assert "bundle/../../verification/widget/test_w.py" in read_paths
    assert str(acceptance_file) in read_paths
    assert any(r[0] == "finish" for r in results)

    for name, arguments, text, is_error in results:
        assert CANARY not in str(text), (name, arguments, text, is_error)