# hotdocs-criterion: sha256:4e8fd9ada1603cefa693f78aefa0d22b08273335e7fd7dca5685df6f833c01ee
import json
import os
from pathlib import Path

import agentic_generator


MARK = "AGENT_FIX_MARK"
FIXTURE_PATH = "../specs/components/widget/acceptance/fixtures/helper.py"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_generator_stand_in(repo_root):
    d = repo_root / "gen" / "generator"
    d.mkdir(parents=True, exist_ok=True)
    write_log = str(repo_root / "write_files.log")
    assets_log = str(repo_root / "check_assets.log")
    no_env = str(repo_root / "NO_ENV")
    src = (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "\n"
        "WRITE_LOG = " + repr(write_log) + "\n"
        "ASSETS_LOG = " + repr(assets_log) + "\n"
        "NO_ENV = " + repr(no_env) + "\n"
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
        "    with open(WRITE_LOG, 'a') as f:\n"
        "        f.write(json.dumps({'component_id': component_id, 'files': files,\n"
        "                            'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
        "\n"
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
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if os.path.exists(NO_ENV):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    (d / "generator.py").write_text(src)


def _write_loop_stand_in(repo_root, script_path, args_path, calls_path):
    d = repo_root / "gen" / "llm-tool-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "ARGS = " + repr(str(args_path)) + "\n"
        "CALLS = " + repr(str(calls_path)) + "\n"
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
        "def _record(name, arguments, text, is_error):\n"
        "    with open(CALLS, 'a') as f:\n"
        "        f.write(json.dumps([name, arguments, text, bool(is_error)]) + '\\n')\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(ARGS, 'w') as f:\n"
        "        json.dump({'system': system, 'prompt': prompt, 'model': model,\n"
        "                   'tools': tools, 'max_turns': max_turns,\n"
        "                   'max_tool_calls': max_tool_calls, 'wall_seconds': wall_seconds,\n"
        "                   'repo_root': None if repo_root is None else str(repo_root),\n"
        "                   'claude_command': claude_command}, f, default=str)\n"
        "    with open(SCRIPT) as f:\n"
        "        steps = json.load(f)\n"
        "    calls = 0\n"
        "    last = ''\n"
        "    for step in steps:\n"
        "        if step['name'] == '__read_listed__':\n"
        "            for p in [line for line in last.split('\\n') if line]:\n"
        "                arguments = {'path': p}\n"
        "                calls += 1\n"
        "                text, is_error = execute('read_file', arguments)\n"
        "                _record('read_file', arguments, text, is_error)\n"
        "            continue\n"
        "        calls += 1\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        _record(step['name'], step['arguments'], text, is_error)\n"
        "        last = text\n"
        "    return _Result('done', [], 1, calls, 'end_turn', None)\n"
    )
    (d / "llm_tool_endpoint.py").write_text(src)


def test_ac_agent_014(tmp_path, monkeypatch):
    repo_root = tmp_path

    # Criterion, test spec and shared fixture files holding the marker.
    comp = repo_root / "specs" / "components" / "widget"
    (comp / "acceptance" / "fixtures").mkdir(parents=True)
    (comp / "acceptance" / "AC-WIDGET-001.md").write_text("AGENT_FIX_MARK = 1\n")
    (comp / "testing.md").write_text("AGENT_FIX_MARK = 1\n")
    (comp / "acceptance" / "fixtures" / "helper.py").write_text("AGENT_FIX_MARK = 1\n")

    _write_generator_stand_in(repo_root)

    scratch_test = "def test_f():\n    import hotdocs_fixtures\n    assert hotdocs_fixtures is not None\n"
    script = [
        {"name": "list_files", "arguments": {"path": "bundle"}},
        {"name": "__read_listed__", "arguments": {}},
        {"name": "read_file", "arguments": {"path": FIXTURE_PATH}},
        {"name": "write_file", "arguments": {"path": "work/widget.py", "content": "A = 1"}},
        {"name": "write_file", "arguments": {"path": "scratch/test_f.py", "content": scratch_test}},
        {"name": "run_scratch_tests", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path = repo_root / "script.json"
    script_path.write_text(json.dumps(script))
    args_path = repo_root / "loop_args.json"
    calls_path = repo_root / "loop_calls.log"
    _write_loop_stand_in(repo_root, script_path, args_path, calls_path)

    # A PYTHONPATH directory that makes hotdocs_fixtures importable in this process's environment.
    pp = repo_root / "pp"
    (pp / "hotdocs_fixtures").mkdir(parents=True)
    (pp / "hotdocs_fixtures" / "__init__.py").write_text("")
    existing = os.environ.get("PYTHONPATH", "")
    monkeypatch.setenv("PYTHONPATH", str(pp) + (os.pathsep + existing if existing else ""))

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(
        bundle, "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    assert args_path.is_file(), "the loop stand-in was never called"
    loop_args = json.loads(args_path.read_text())
    assert MARK not in loop_args["system"]
    assert MARK not in loop_args["prompt"]

    assert calls_path.is_file(), "no tool call was recorded"
    records = [json.loads(line) for line in calls_path.read_text().splitlines() if line.strip()]
    assert records, "no tool call was recorded"

    for name, arguments, text, is_error in records:
        assert MARK not in text, (name, arguments, text)

    # The bundle listing was non-empty and each listed file was read.
    list_records = [r for r in records if r[0] == "list_files"]
    assert len(list_records) == 1
    listed = [p for p in list_records[0][2].split("\n") if p]
    assert listed, list_records[0]
    listed_reads = [r for r in records if r[0] == "read_file" and r[1].get("path") in listed]
    assert len(listed_reads) == len(listed)

    fixture_reads = [r for r in records if r[0] == "read_file" and r[1].get("path") == FIXTURE_PATH]
    assert len(fixture_reads) == 1
    _, _, text, is_error = fixture_reads[0]
    assert is_error is True, fixture_reads[0]
    assert text.startswith("path not allowed:"), text

    scratch_runs = [r for r in records if r[0] == "run_scratch_tests"]
    assert len(scratch_runs) == 1
    run_text = scratch_runs[0][2]
    assert not run_text.startswith("0\n"), run_text
    assert "hotdocs_fixtures" in run_text, run_text