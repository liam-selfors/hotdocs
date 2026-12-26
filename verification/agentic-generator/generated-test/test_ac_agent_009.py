# hotdocs-criterion: sha256:2202a29b9b567e8a9cb742280fcfaf4d9405808dbbbccccbe73f5373b8c27304
import json
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_STANDIN = (
    "import json\n"
    "from dataclasses import dataclass, field\n"
    "from pathlib import Path\n"
    "\n"
    "LOG = __LOG__\n"
    "\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(entry) + '\\n')\n"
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
    "    _log({'call': 'write_files', 'component_id': component_id, 'files': dict(files), 'repo_root': str(repo_root)})\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _log({'call': 'check_assets', 'component_id': component_id, 'files': dict(files), 'repo_root': str(repo_root)})\n"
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


LOOP_STANDIN = (
    "import json\n"
    "\n"
    "SCRIPT = __SCRIPT__\n"
    "LOG = __LOG__\n"
    "ARGS_LOG = __ARGS_LOG__\n"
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
    "    with open(ARGS_LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'model': model, 'tools': [t['name'] for t in tools],\n"
    "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls}) + '\\n')\n"
    "    with open(SCRIPT, encoding='utf-8') as f:\n"
    "        steps = json.load(f)\n"
    "    count = 0\n"
    "    for name, arguments in steps:\n"
    "        text, is_error = execute(name, arguments)\n"
    "        count += 1\n"
    "        with open(LOG, 'a', encoding='utf-8') as f:\n"
    "            f.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
    "    return _Result('done', [], 1, count, 'end_turn', None)\n"
)


def _setup(tmp_path, script):
    repo_root = tmp_path / "repo"
    (repo_root / "gen" / "generator").mkdir(parents=True)
    (repo_root / "gen" / "llm-tool-endpoint").mkdir(parents=True)
    gen_log = tmp_path / "generator.log"
    loop_log = tmp_path / "loop.log"
    args_log = tmp_path / "loop_args.log"
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps(script), encoding="utf-8")

    (repo_root / "gen" / "generator" / "generator.py").write_text(
        GENERATOR_STANDIN.replace("__LOG__", repr(str(gen_log))), encoding="utf-8"
    )
    (repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py").write_text(
        LOOP_STANDIN.replace("__SCRIPT__", repr(str(script_path)))
        .replace("__LOG__", repr(str(loop_log)))
        .replace("__ARGS_LOG__", repr(str(args_log))),
        encoding="utf-8",
    )
    return repo_root, loop_log


def _recorded(loop_log):
    lines = [line for line in Path(loop_log).read_text(encoding="utf-8").splitlines() if line.strip()]
    return [json.loads(line) for line in lines]


def _bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def test_tools_paths_limits_and_cut(tmp_path, monkeypatch):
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
        script.append(["write_file", {"path": "scratch/f" + str(i).zfill(3) + ".py", "content": "x = 0"}])
    script += [
        ["write_file", {"path": "scratch/f198.py", "content": "x = 0"}],
        ["write_file", {"path": "work/pkg/a.py", "content": "A = 2"}],
        ["read_file", {"path": "work/pkg/a.py"}],
        ["delete_file", {"path": "work/pkg/b.py"}],
        ["write_file", {"path": "scratch/f198.py", "content": "x = 0"}],
        ["finish", {"summary": "done"}],
    ]

    repo_root, loop_log = _setup(tmp_path, script)

    agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    expected = [
        ("wrote work/pkg/a.py", False),
        ("wrote work/pkg/b.py", False),
        ("work/pkg/a.py\nwork/pkg/b.py", False),
        ("not found: work/pkg", True),
        ("wrote scratch/long.txt", False),
        ("y" * 8192 + "\n[truncated]", False),
    ]
    for i in range(1, 198):
        expected.append(("wrote scratch/f" + str(i).zfill(3) + ".py", False))
    expected += [
        ("too many files: limit 200", True),
        ("wrote work/pkg/a.py", False),
        ("A = 2", False),
        ("deleted work/pkg/b.py", False),
        ("wrote scratch/f198.py", False),
        ("finished", False),
    ]

    records = _recorded(loop_log)
    got = [(r[2], r[3]) for r in records]
    assert len(got) == len(expected)
    for index, (g, e) in enumerate(zip(got, expected)):
        assert g[0] == e[0], "call " + str(index) + " text " + repr(g[0][:200])
        assert isinstance(g[1], bool), "call " + str(index) + " is_error not bool: " + repr(g[1])
        assert g[1] == e[1], "call " + str(index) + " is_error " + repr(g[1])
    assert got == expected


def test_check_import_unisolated(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    script = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1"}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    repo_root, loop_log = _setup(tmp_path, script)

    result = agentic_generator.generate_agentic(
        _bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    records = _recorded(loop_log)
    check = [r for r in records if r[0] == "check_import"]
    assert len(check) == 1
    assert (check[0][2], check[0][3]) == ("0\n", False)
    assert isinstance(check[0][3], bool)
    assert field(result, "isolation") == "unisolated"