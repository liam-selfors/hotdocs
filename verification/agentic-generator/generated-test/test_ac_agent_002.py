# hotdocs-criterion: sha256:c4a707a54f618e70f4ed11c37bb59203da88ed3aeeebac91c00bcd661195652d
import json
import sys
from pathlib import Path

import agentic_generator


GENERATOR_SRC = (
    "import json\n"
    "import os\n"
    "from dataclasses import dataclass, field\n"
    "from pathlib import Path\n"
    "\n"
    "LOG_DIR = __LOG_DIR__\n"
    "\n"
    "def _log(name, payload):\n"
    "    with open(os.path.join(LOG_DIR, name), 'a') as f:\n"
    "        f.write(json.dumps(payload) + '\\n')\n"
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
    "def check_write_allowed(bundle, repo_root=None):\n"
    "    return None\n"
    "\n"
    "def render_prompt_sections(bundle, retry_feedback=None):\n"
    "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
    "\n"
    "def write_files(component_id, files, repo_root=None):\n"
    "    _log('write_files.log', {'component_id': component_id, 'files': files, 'repo_root': str(repo_root)})\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _log('check_assets.log', {'component_id': component_id, 'files': files, 'repo_root': str(repo_root)})\n"
    "    for content in files.values():\n"
    "        if 'bad' in content:\n"
    "            return ('malformed_layout', ['static/app.txt: bad'])\n"
    "    return (None, [])\n"
    "\n"
    "def check_asset_environment(component_id, repo_root=None):\n"
    "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
    "        return ('environment', ['fake needs fakeprog >= 2'])\n"
    "    return (None, [])\n"
)


LOOP_SRC = (
    "import json\n"
    "\n"
    "ARGS_LOG = __ARGS_LOG__\n"
    "RESULTS_LOG = __RESULTS_LOG__\n"
    "SCRIPT = __SCRIPT__\n"
    "\n"
    "class _Result:\n"
    "    def __init__(self, **kw):\n"
    "        self.text = kw['text']\n"
    "        self.transcript = kw['transcript']\n"
    "        self.turns = kw['turns']\n"
    "        self.tool_calls = kw['tool_calls']\n"
    "        self.stop = kw['stop']\n"
    "        self.model_call_error = kw['model_call_error']\n"
    "    def to_dict(self):\n"
    "        return {'text': self.text, 'transcript': self.transcript, 'turns': self.turns,\n"
    "                'tool_calls': self.tool_calls, 'stop': self.stop,\n"
    "                'model_call_error': self.model_call_error}\n"
    "\n"
    "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40, max_tool_calls=120,\n"
    "                  wall_seconds=1800.0, repo_root=None, claude_command='claude'):\n"
    "    with open(ARGS_LOG, 'a') as f:\n"
    "        f.write(json.dumps({\n"
    "            'system': system, 'prompt': prompt, 'model': model,\n"
    "            'tool_names': [t['name'] for t in tools], 'tools': tools,\n"
    "            'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
    "            'wall_seconds': wall_seconds,\n"
    "            'repo_root': None if repo_root is None else str(repo_root),\n"
    "            'claude_command': claude_command,\n"
    "        }) + '\\n')\n"
    "    with open(SCRIPT) as f:\n"
    "        steps = json.load(f)\n"
    "    count = 0\n"
    "    for step in steps:\n"
    "        text, is_error = execute(step['name'], step['arguments'])\n"
    "        count += 1\n"
    "        with open(RESULTS_LOG, 'a') as f:\n"
    "            f.write(json.dumps([step['name'], step['arguments'], text, bool(is_error)]) + '\\n')\n"
    "    return _Result(text='done', transcript=[], turns=count, tool_calls=count,\n"
    "                   stop='end_turn', model_call_error=None)\n"
)


SCRIPT = [
    {"name": "list_files", "arguments": {"path": "bundle"}},
    {"name": "read_file", "arguments": {"path": "bundle/01-spec.md"}},
    {"name": "read_file", "arguments": {"path": "bundle/02-component-interface.md"}},
    {"name": "write_file", "arguments": {"path": "bundle/x.md", "content": "x"}},
    {"name": "list_files", "arguments": {"path": "work"}},
    {"name": "finish", "arguments": {"summary": "done"}},
]


def _build(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    repo_root.mkdir()
    logs.mkdir()

    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(
        GENERATOR_SRC.replace("__LOG_DIR__", repr(str(logs)))
    )

    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps(SCRIPT))
    args_log = logs / "loop_args.log"
    results_log = logs / "loop_results.log"

    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        LOOP_SRC.replace("__ARGS_LOG__", repr(str(args_log)))
        .replace("__RESULTS_LOG__", repr(str(results_log)))
        .replace("__SCRIPT__", repr(str(script_path)))
    )
    return repo_root, args_log, results_log


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def _read_lines(path):
    assert path.exists(), str(path) + " was never written"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _run(monkeypatch, repo_root):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    return agentic_generator.generate_agentic(
        _bundle(), "m", repo_root=repo_root, max_turns=7
    )


def test_ac_agent_002_sandbox_tools_and_texts(tmp_path, monkeypatch):
    repo_root, args_log, results_log = _build(tmp_path)

    _run(monkeypatch, repo_root)

    results = _read_lines(results_log)
    assert [r[0] for r in results] == [
        "list_files", "read_file", "read_file", "write_file", "list_files", "finish",
    ]
    texts = [r[2] for r in results]
    errors = [r[3] for r in results]

    assert texts[0] == "bundle/01-spec.md\nbundle/02-component-interface.md"
    assert errors[0] is False
    assert texts[1] == "SPEC TEXT"
    assert errors[1] is False
    assert texts[2] == "IFACE TEXT"
    assert errors[2] is False
    assert texts[3].startswith("path not allowed:")
    assert errors[3] is True
    assert texts[4] == ""
    assert errors[4] is False
    assert texts[5] == "finished"
    assert errors[5] is False

    calls = _read_lines(args_log)
    assert len(calls) == 1
    call = calls[0]
    assert call["tool_names"] == [
        "list_files", "read_file", "write_file", "delete_file",
        "check_import", "run_scratch_tests", "finish",
    ]
    assert call["max_turns"] == 7
    assert call["model"] == "m"

    system = call["system"]
    for needle in ("work/", "scratch/", "widget_maker.py", "finish"):
        assert needle in system, needle + " not in system text: " + repr(system)

    prompt = call["prompt"]
    assert "bundle/01-spec.md" in prompt
    assert "bundle/02-component-interface.md" in prompt


def test_ac_agent_002_system_names_declared_asset(tmp_path, monkeypatch):
    repo_root, args_log, results_log = _build(tmp_path)

    comp_dir = repo_root / "specs" / "components" / "widget-maker"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-widget-maker\n"
        "title: Widget Maker\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/widget-maker/\n"
        "assets: [fake:static/app.txt]\n"
        "---\n"
        "\n"
        "# Widget Maker\n"
        "\n"
        "Makes widgets.\n"
    )

    _run(monkeypatch, repo_root)

    calls = _read_lines(args_log)
    assert len(calls) == 1
    system = calls[0]["system"]
    assert "static/app.txt" in system, repr(system)
    for needle in ("work/", "scratch/", "widget_maker.py", "finish"):
        assert needle in system, needle + " not in system text: " + repr(system)