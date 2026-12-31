# hotdocs-criterion: sha256:480dfa69cd874ea20280ce4fcde22542ee89046bfd2763eddbd05d5fbce54b17
import json
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def generator_source(log_path):
    return (
        "import dataclasses\n"
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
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
        "def _log(entry):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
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
        "    _log(['write_files', component_id, dict(files), str(repo_root)])\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    _log(['check_assets', component_id, dict(files), str(repo_root)])\n"
        "    if any('bad' in content for content in files.values()):\n"
        "        return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )


def loop_source(script_path, record_path, args_path):
    return (
        "import json\n"
        "\n"
        "SCRIPT_PATH = " + repr(str(script_path)) + "\n"
        "RECORD_PATH = " + repr(str(record_path)) + "\n"
        "ARGS_PATH = " + repr(str(args_path)) + "\n"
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
        "        return {'text': self.text, 'transcript': self.transcript,\n"
        "                'turns': self.turns, 'tool_calls': self.tool_calls,\n"
        "                'stop': self.stop, 'model_call_error': self.model_call_error}\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    names = [t['name'] if isinstance(t, dict) else getattr(t, 'name', None) for t in tools]\n"
        "    with open(ARGS_PATH, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'model': model, 'tools': names,\n"
        "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds,\n"
        "                            'repo_root': None if repo_root is None else str(repo_root),\n"
        "                            'claude_command': claude_command}) + '\\n')\n"
        "    with open(SCRIPT_PATH, encoding='utf-8') as f:\n"
        "        script = json.load(f)\n"
        "    count = 0\n"
        "    for step in script:\n"
        "        name, arguments = step[0], step[1]\n"
        "        text, is_error = execute(name, arguments)\n"
        "        count += 1\n"
        "        with open(RECORD_PATH, 'a', encoding='utf-8') as f:\n"
        "            f.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
        "    return ToolLoopResult('done', [], 1, count, 'end_turn', None)\n"
    )


def setup_repo(tmp_path, script):
    repo_root = tmp_path / "repo"
    io_dir = tmp_path / "io"
    io_dir.mkdir()
    (repo_root / "gen" / "generator").mkdir(parents=True)
    (repo_root / "gen" / "llm-tool-endpoint").mkdir(parents=True)
    script_path = io_dir / "script.json"
    record_path = io_dir / "record.jsonl"
    args_path = io_dir / "loop_args.jsonl"
    gen_log = io_dir / "generator.jsonl"
    script_path.write_text(json.dumps(script), encoding="utf-8")
    (repo_root / "gen" / "generator" / "generator.py").write_text(
        generator_source(gen_log), encoding="utf-8"
    )
    (repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py").write_text(
        loop_source(script_path, record_path, args_path), encoding="utf-8"
    )
    return repo_root, record_path


def read_records(record_path):
    lines = record_path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def make_bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }


def scratch_name(i):
    return "scratch/f" + str(i).zfill(3) + ".py"


def test_ac_agent_009_tools_paths_limits_and_errors(tmp_path, monkeypatch):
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
        script.append(["write_file", {"path": scratch_name(i), "content": "x = 0"}])
    script += [
        ["write_file", {"path": "scratch/f198.py", "content": "x = 0"}],
        ["write_file", {"path": "work/pkg/a.py", "content": "A = 2"}],
        ["read_file", {"path": "work/pkg/a.py"}],
        ["delete_file", {"path": "work/pkg/b.py"}],
        ["write_file", {"path": "scratch/f198.py", "content": "x = 0"}],
        ["finish", {"summary": "done"}],
    ]

    repo_root, record_path = setup_repo(tmp_path, script)

    agentic_generator.generate_agentic(make_bundle(), "m", repo_root=repo_root)

    records = read_records(record_path)
    pairs = [(r[2], r[3]) for r in records]

    expected = [
        ("wrote work/pkg/a.py", False),
        ("wrote work/pkg/b.py", False),
        ("work/pkg/a.py\nwork/pkg/b.py", False),
        ("not found: work/pkg", True),
        ("wrote scratch/long.txt", False),
        ("y" * 8192 + "\n[truncated]", False),
    ]
    for i in range(1, 198):
        expected.append(("wrote " + scratch_name(i), False))
    expected += [
        ("too many files: limit 200", True),
        ("wrote work/pkg/a.py", False),
        ("A = 2", False),
        ("deleted work/pkg/b.py", False),
        ("wrote scratch/f198.py", False),
        ("finished", False),
    ]

    assert len(pairs) == len(expected)
    for index, (got, want) in enumerate(zip(pairs, expected)):
        assert got == want, "call " + str(index) + " (" + records[index][0] + "): " + repr(got)[:300]


def test_ac_agent_009_unisolated_check_import(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    script = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1"}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    repo_root, record_path = setup_repo(tmp_path, script)

    result = agentic_generator.generate_agentic(
        make_bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    records = read_records(record_path)
    check_records = [r for r in records if r[0] == "check_import"]
    assert len(check_records) == 1
    assert (check_records[0][2], check_records[0][3]) == ("0\n", False)
    assert field(result, "isolation") == "unisolated"