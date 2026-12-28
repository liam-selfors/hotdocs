# hotdocs-criterion: sha256:00a0d6b9a6ca1e81cf57f28f9bff54e410fb2a50b168fcee31ab3207e5e23d6d
import json
from pathlib import Path

import agentic_generator


CANARY = "CANARY-7f3a"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _generator_source(log_path):
    return (
        "import json\n"
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry, default=str) + '\\n')\n"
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
        "    _log({'call': 'write_files', 'component_id': component_id, 'files': files, 'repo_root': repo_root})\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    _log({'call': 'check_assets', 'component_id': component_id, 'files': files, 'repo_root': repo_root})\n"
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


def _loop_source(script_path, calls_path, args_path):
    return (
        "import json\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "CALLS = " + repr(str(calls_path)) + "\n"
        "ARGS = " + repr(str(args_path)) + "\n"
        "\n"
        "\n"
        "class ToolLoopResult:\n"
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
        "def _record(name, arguments, text, is_error):\n"
        "    with open(CALLS, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'name': name, 'arguments': arguments,\n"
        "                             'text': str(text), 'is_error': bool(is_error)}) + '\\n')\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40, max_tool_calls=120,\n"
        "                  wall_seconds=1800.0, repo_root=None, claude_command='claude'):\n"
        "    with open(ARGS, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                             'tools': tools, 'max_turns': max_turns,\n"
        "                             'max_tool_calls': max_tool_calls, 'wall_seconds': wall_seconds,\n"
        "                             'repo_root': repo_root, 'claude_command': claude_command},\n"
        "                            default=str) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as fh:\n"
        "        steps = json.load(fh)\n"
        "    count = 0\n"
        "    for step in steps:\n"
        "        name = step['name']\n"
        "        arguments = step['arguments']\n"
        "        text, is_error = execute(name, arguments)\n"
        "        count += 1\n"
        "        _record(name, arguments, text, is_error)\n"
        "        if name == 'list_files' and not is_error and text:\n"
        "            for line in str(text).split('\\n'):\n"
        "                if line:\n"
        "                    args2 = {'path': line}\n"
        "                    text2, err2 = execute('read_file', args2)\n"
        "                    count += 1\n"
        "                    _record('read_file', args2, text2, err2)\n"
        "    return ToolLoopResult('done', [], 1, count, 'end_turn', None)\n"
    )


def test_ac_agent_008_no_repository_text_reaches_model(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()

    acceptance_file = repo_root / "specs" / "components" / "widget" / "acceptance" / "AC-W-1.md"
    _write(acceptance_file, "# AC-W-1\n\nSecret criterion text " + CANARY + "\n")
    _write(
        repo_root / "verification" / "widget" / "test_w.py",
        "# " + CANARY + "\ndef test_w():\n    assert " + repr(CANARY) + "\n",
    )

    gen_log = logs / "generator.log"
    script_path = logs / "script.json"
    calls_path = logs / "calls.jsonl"
    args_path = logs / "args.jsonl"

    _write(repo_root / "gen" / "generator" / "generator.py", _generator_source(gen_log))
    _write(
        repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py",
        _loop_source(script_path, calls_path, args_path),
    )

    absolute_path = str(acceptance_file)
    escape_paths = [
        "../specs/components/widget/acceptance/AC-W-1.md",
        "bundle/../../verification/widget/test_w.py",
        absolute_path,
    ]
    script = [
        {"name": "list_files", "arguments": {"path": "bundle"}},
        {"name": "list_files", "arguments": {"path": "work"}},
        {"name": "list_files", "arguments": {"path": "scratch"}},
    ]
    for p in escape_paths:
        script.append({"name": "read_file", "arguments": {"path": p}})
    script.append({"name": "finish", "arguments": {"summary": "done"}})
    script_path.write_text(json.dumps(script), encoding="utf-8")

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(bundle, "m", repo_root=repo_root)

    # The loop stand-in ran and received system text and prompt.
    assert args_path.is_file(), "loop stand-in was never called"
    arg_records = [json.loads(line) for line in args_path.read_text(encoding="utf-8").splitlines() if line]
    assert arg_records, "loop stand-in recorded no arguments"

    # Every scripted call was recorded.
    assert calls_path.is_file(), "loop stand-in recorded no tool calls"
    call_records = [json.loads(line) for line in calls_path.read_text(encoding="utf-8").splitlines() if line]
    recorded_read_paths = [
        c["arguments"].get("path") for c in call_records if c["name"] == "read_file"
    ]
    for p in escape_paths:
        assert p in recorded_read_paths, "escape read not recorded: " + p
    assert any(c["name"] == "finish" for c in call_records)
    listed_names = [c["arguments"].get("path") for c in call_records if c["name"] == "list_files"]
    assert listed_names == ["bundle", "work", "scratch"]

    # Then: the canary appears in no recorded tool result ...
    for c in call_records:
        assert CANARY not in c["text"], (
            "canary leaked through " + c["name"] + " " + json.dumps(c["arguments"]) + ": " + c["text"]
        )

    # ... nor in the system text or prompt the loop stand-in received.
    for rec in arg_records:
        system = rec["system"]
        prompt = rec["prompt"]
        assert CANARY not in str(system), "canary leaked into system text"
        assert CANARY not in str(prompt), "canary leaked into prompt"