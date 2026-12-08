# hotdocs-criterion: sha256:6e46c378c7ce9d8cb671d38bc4ce019739598fd2f4ae5b73fff2a9f8ec9d3b11
import json
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_generator_stand_in(repo_root):
    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True, exist_ok=True)
    write_log = str(repo_root / "write_files.log")
    assets_log = str(repo_root / "check_assets.log")
    no_env = str(repo_root / "NO_ENV")
    src = (
        "import dataclasses\n"
        "import json\n"
        "import os\n"
        "\n"
        "WRITE_LOG = " + repr(write_log) + "\n"
        "ASSETS_LOG = " + repr(assets_log) + "\n"
        "NO_ENV = " + repr(no_env) + "\n"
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
        "    return None\n"
        "\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
        "\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    with open(WRITE_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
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
    (gen_dir / "generator.py").write_text(src, encoding="utf-8")


def _write_loop_stand_in(repo_root, script):
    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True, exist_ok=True)
    script_path = repo_root / "script.json"
    script_path.write_text(json.dumps(script), encoding="utf-8")
    calls_log = str(repo_root / "calls.log")
    args_log = str(repo_root / "loop_args.log")
    src = (
        "import json\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "CALLS_LOG = " + repr(calls_log) + "\n"
        "ARGS_LOG = " + repr(args_log) + "\n"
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
        "    with open(ARGS_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                             'tools': [t.get('name') for t in tools],\n"
        "                             'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
        "                             'wall_seconds': wall_seconds,\n"
        "                             'repo_root': None if repo_root is None else str(repo_root),\n"
        "                             'claude_command': claude_command}) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as fh:\n"
        "        steps = json.load(fh)\n"
        "    count = 0\n"
        "    for name, arguments in steps:\n"
        "        text, is_error = execute(name, arguments)\n"
        "        count += 1\n"
        "        with open(CALLS_LOG, 'a', encoding='utf-8') as fh:\n"
        "            fh.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
        "    return _Result('done', [], 1, count, 'end_turn', None)\n"
    )
    (loop_dir / "llm_tool_endpoint.py").write_text(src, encoding="utf-8")


def _read_calls(repo_root):
    path = repo_root / "calls.log"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def test_ac_agent_009_tool_rules_limits_and_truncation(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    script = [
        ["write_file", {"path": "work/pkg/a.py", "content": "A = 1"}],
        ["write_file", {"path": "work/pkg/b.py", "content": "B = 2"}],
        ["list_files", {"path": "work"}],
        ["read_file", {"path": "work/pkg"}],
        ["write_file", {"path": "scratch/long.txt", "content": "y" * 9000}],
        ["read_file", {"path": "scratch/long.txt"}],
    ]
    for i in range(1, 198):
        script.append(["write_file", {"path": "scratch/f%03d.py" % i, "content": "x = 0"}])
    script += [
        ["write_file", {"path": "scratch/f198.py", "content": "x = 0"}],
        ["write_file", {"path": "work/pkg/a.py", "content": "A = 2"}],
        ["read_file", {"path": "work/pkg/a.py"}],
        ["delete_file", {"path": "work/pkg/b.py"}],
        ["write_file", {"path": "scratch/f198.py", "content": "x = 0"}],
        ["finish", {"summary": "done"}],
    ]

    _write_generator_stand_in(repo_root)
    _write_loop_stand_in(repo_root, script)

    agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    calls = _read_calls(repo_root)
    got = [(c[2], c[3]) for c in calls]

    expected = [
        ("wrote work/pkg/a.py", False),
        ("wrote work/pkg/b.py", False),
        ("work/pkg/a.py\nwork/pkg/b.py", False),
        ("not found: work/pkg", True),
        ("wrote scratch/long.txt", False),
        ("y" * 8192 + "\n[truncated]", False),
    ]
    for i in range(1, 198):
        expected.append(("wrote scratch/f%03d.py" % i, False))
    expected += [
        ("too many files: limit 200", True),
        ("wrote work/pkg/a.py", False),
        ("A = 2", False),
        ("deleted work/pkg/b.py", False),
        ("wrote scratch/f198.py", False),
        ("finished", False),
    ]

    assert len(got) == len(expected)
    for index, (actual, want) in enumerate(zip(got, expected)):
        assert actual[0] == want[0], "call %d text" % index
        assert actual[1] is want[1], "call %d is_error" % index


def test_ac_agent_009_check_import_unisolated(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    script = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1"}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    _write_generator_stand_in(repo_root)
    _write_loop_stand_in(repo_root, script)

    result = agentic_generator.generate_agentic(
        _bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    calls = _read_calls(repo_root)
    check_calls = [c for c in calls if c[0] == "check_import"]
    assert len(check_calls) == 1
    assert check_calls[0][2] == "0\n"
    assert check_calls[0][3] is False
    assert field(result, "isolation") == "unisolated"