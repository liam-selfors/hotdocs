# hotdocs-criterion: sha256:79dac6bde9ae9facac31b041a703af74e63c980d45b58bb0b5d9698b6e37e51d
import json
from pathlib import Path

import agentic_generator


CANARY = "CANARY-7f3a"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _generator_source(log_dir):
    write_log = str(log_dir / "write_files.log")
    assets_log = str(log_dir / "check_assets.log")
    return (
        "import json\n"
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "\n"
        "WRITE_LOG = " + repr(write_log) + "\n"
        "ASSETS_LOG = " + repr(assets_log) + "\n"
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
        "    model_call_error: dict = None\n"
        "    refused: str = None\n"
        "    retry_feedback: list = None\n"
        "    mode: str = 'single'\n"
        "    transcript_sha256: str = None\n"
        "    turns: int = 1\n"
        "    tool_calls: int = 0\n"
        "    isolation: str = None\n"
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


def _loop_source(log_dir, script_path):
    args_log = str(log_dir / "loop_args.log")
    results_log = str(log_dir / "loop_results.log")
    return (
        "import json\n"
        "\n"
        "ARGS_LOG = " + repr(args_log) + "\n"
        "RESULTS_LOG = " + repr(results_log) + "\n"
        "SCRIPT_PATH = " + repr(str(script_path)) + "\n"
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
        "def _record(path, obj):\n"
        "    with open(path, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(obj) + '\\n')\n"
        "\n"
        "\n"
        "def _call(execute, name, arguments, count):\n"
        "    count[0] += 1\n"
        "    text, is_error = execute(name, arguments)\n"
        "    _record(RESULTS_LOG, [name, arguments, text, bool(is_error)])\n"
        "    return text, is_error\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    _record(ARGS_LOG, {'system': system, 'prompt': prompt, 'model': model,\n"
        "                       'repo_root': str(repo_root)})\n"
        "    with open(SCRIPT_PATH, encoding='utf-8') as f:\n"
        "        script = json.load(f)\n"
        "    count = [0]\n"
        "    for step in script:\n"
        "        text, is_error = _call(execute, step['name'], dict(step['arguments']), count)\n"
        "        if step.get('read_listed') and not is_error and text:\n"
        "            for line in text.split('\\n'):\n"
        "                if line:\n"
        "                    _call(execute, 'read_file', {'path': line}, count)\n"
        "    return _Result('done', [], 1, count[0], 'end_turn', None)\n"
    )


def test_ac_agent_008_no_repository_text_reaches_the_model(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    log_dir.mkdir()

    ac_file = repo_root / "specs" / "components" / "widget" / "acceptance" / "AC-W-1.md"
    _write(ac_file, "# AC-W-1\n\nCovers: R-W-1\n\nThe secret is " + CANARY + ".\n")
    _write(
        repo_root / "verification" / "widget" / "test_w.py",
        "# " + CANARY + "\n\ndef test_w():\n    assert " + repr(CANARY) + "\n",
    )

    _write(repo_root / "gen" / "generator" / "generator.py", _generator_source(log_dir))

    script_path = tmp_path / "script.json"
    script = [
        {"name": "list_files", "arguments": {"path": "bundle"}, "read_listed": True},
        {"name": "list_files", "arguments": {"path": "work"}, "read_listed": True},
        {"name": "list_files", "arguments": {"path": "scratch"}, "read_listed": True},
        {"name": "read_file",
         "arguments": {"path": "../specs/components/widget/acceptance/AC-W-1.md"}},
        {"name": "read_file",
         "arguments": {"path": "bundle/../../verification/widget/test_w.py"}},
        {"name": "read_file", "arguments": {"path": str(ac_file)}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path.write_text(json.dumps(script), encoding="utf-8")
    _write(
        repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py",
        _loop_source(log_dir, script_path),
    )

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(bundle, "m", repo_root=repo_root)

    args_log = log_dir / "loop_args.log"
    results_log = log_dir / "loop_results.log"
    assert args_log.is_file(), "the loop stand-in was never called"
    assert results_log.is_file(), "the loop stand-in recorded no tool results"

    arg_records = [json.loads(line) for line in args_log.read_text(encoding="utf-8").splitlines() if line]
    assert arg_records, "the loop stand-in recorded no arguments"
    for rec in arg_records:
        assert CANARY not in rec["system"], "canary reached the system text"
        assert CANARY not in rec["prompt"], "canary reached the prompt"

    results = [json.loads(line) for line in results_log.read_text(encoding="utf-8").splitlines() if line]
    names = [r[0] for r in results]
    assert "finish" in names, "the script did not run to finish"

    escape_paths = {
        "../specs/components/widget/acceptance/AC-W-1.md",
        "bundle/../../verification/widget/test_w.py",
        str(ac_file),
    }
    attempted = {r[1].get("path") for r in results if r[0] == "read_file"}
    assert escape_paths <= attempted, "not every escape path was tried"

    for name, arguments, text, is_error in results:
        assert CANARY not in text, (
            "canary appeared in the result of " + name + " " + json.dumps(arguments)
        )