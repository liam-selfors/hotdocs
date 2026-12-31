# hotdocs-criterion: sha256:76e455b32ef0c1f693a0a6f9d6f400991d11a5e258f75c99911110bf9861f44a
import json
from pathlib import Path

import agentic_generator


CANARY = "CANARY-7f3a"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _generator_source(write_log, assets_log):
    return (
        "import json\n"
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "\n"
        "WRITE_LOG = " + repr(str(write_log)) + "\n"
        "ASSETS_LOG = " + repr(str(assets_log)) + "\n"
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
        "    with open(WRITE_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a', encoding='utf-8') as f:\n"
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


def _loop_source(args_log, calls_log, script_path):
    return (
        "import json\n"
        "from dataclasses import dataclass, field, asdict\n"
        "\n"
        "ARGS_LOG = " + repr(str(args_log)) + "\n"
        "CALLS_LOG = " + repr(str(calls_log)) + "\n"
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
        "def _call(execute, name, arguments):\n"
        "    text, is_error = execute(name, arguments)\n"
        "    with open(CALLS_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps([name, arguments, str(text), bool(is_error)]) + '\\n')\n"
        "    return str(text), bool(is_error)\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(ARGS_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                            'tools': tools, 'max_turns': max_turns,\n"
        "                            'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds,\n"
        "                            'repo_root': str(repo_root),\n"
        "                            'claude_command': claude_command}, default=str) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as f:\n"
        "        steps = json.load(f)\n"
        "    listed = []\n"
        "    calls = 0\n"
        "    for step in steps:\n"
        "        kind = step['kind']\n"
        "        if kind == 'list':\n"
        "            text, is_error = _call(execute, 'list_files', {'path': step['path']})\n"
        "            calls += 1\n"
        "            if not is_error and text:\n"
        "                listed.extend(line for line in text.split('\\n') if line)\n"
        "        elif kind == 'read_listed':\n"
        "            for p in listed:\n"
        "                _call(execute, 'read_file', {'path': p})\n"
        "                calls += 1\n"
        "        else:\n"
        "            _call(execute, step['name'], step['arguments'])\n"
        "            calls += 1\n"
        "    return ToolLoopResult(text='done', transcript=[], turns=1, tool_calls=calls,\n"
        "                          stop='end_turn', model_call_error=None)\n"
    )


def test_ac_agent_008_no_repository_text_reaches_model(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()

    acceptance_file = repo_root / "specs" / "components" / "widget" / "acceptance" / "AC-W-1.md"
    verification_file = repo_root / "verification" / "widget" / "test_w.py"
    _write(acceptance_file, "# AC-W-1\n\nCovers: R-W-1\n\nSecret criterion " + CANARY + "\n")
    _write(verification_file, "# " + CANARY + "\ndef test_w():\n    assert '" + CANARY + "'\n")
    assert CANARY in acceptance_file.read_text(encoding="utf-8")
    assert CANARY in verification_file.read_text(encoding="utf-8")

    args_log = logs / "loop_args.jsonl"
    calls_log = logs / "loop_calls.jsonl"
    script_path = logs / "script.json"
    write_log = logs / "write_files.jsonl"
    assets_log = logs / "check_assets.jsonl"

    _write(repo_root / "gen" / "generator" / "generator.py",
           _generator_source(write_log, assets_log))
    _write(repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py",
           _loop_source(args_log, calls_log, script_path))

    bad_paths = [
        "../specs/components/widget/acceptance/AC-W-1.md",
        "bundle/../../verification/widget/test_w.py",
        str(acceptance_file),
    ]
    script = [
        {"kind": "list", "path": "bundle"},
        {"kind": "list", "path": "work"},
        {"kind": "list", "path": "scratch"},
        {"kind": "read_listed"},
    ]
    for p in bad_paths:
        script.append({"kind": "call", "name": "read_file", "arguments": {"path": p}})
    script.append({"kind": "call", "name": "finish", "arguments": {"summary": "done"}})
    script_path.write_text(json.dumps(script), encoding="utf-8")

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(bundle, "m", repo_root=repo_root)

    # The loop stand-in ran exactly once and received system text and prompt.
    assert args_log.is_file(), "loop stand-in was never called"
    arg_lines = [line for line in args_log.read_text(encoding="utf-8").splitlines() if line]
    assert len(arg_lines) == 1
    loop_args = json.loads(arg_lines[0])
    assert CANARY not in str(loop_args["system"])
    assert CANARY not in str(loop_args["prompt"])

    # Every scripted tool call was recorded.
    assert calls_log.is_file(), "no tool call was recorded"
    records = [json.loads(line) for line in calls_log.read_text(encoding="utf-8").splitlines() if line]
    assert records, "no tool call was recorded"

    recorded_paths = [r[1].get("path") for r in records if r[0] == "read_file"]
    for p in bad_paths:
        assert p in recorded_paths, "escaping read was not attempted: " + repr(p)
    assert any(r[0] == "finish" for r in records)

    # Sanity: the bundle's own files were listed and read.
    bundle_reads = [r for r in records
                    if r[0] == "read_file" and str(r[1].get("path", "")).startswith("bundle/")]
    assert bundle_reads, "no bundle file was listed and read"

    # Then: the canary appears in no recorded tool result.
    for name, arguments, text, is_error in records:
        assert CANARY not in text, (
            "canary leaked through " + name + " " + repr(arguments) + ": " + repr(text)
        )