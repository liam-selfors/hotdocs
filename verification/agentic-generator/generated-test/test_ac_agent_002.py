# hotdocs-criterion: sha256:6621ae120048f5a2547c4cd70bfdf6be4aba229a025780e5143fc389c6cd5780
import json
from pathlib import Path

import agentic_generator


SCRIPT = [
    {"name": "list_files", "arguments": {"path": "bundle"}},
    {"name": "read_file", "arguments": {"path": "bundle/01-spec.md"}},
    {"name": "read_file", "arguments": {"path": "bundle/02-component-interface.md"}},
    {"name": "write_file", "arguments": {"path": "bundle/x.md", "content": "x"}},
    {"name": "list_files", "arguments": {"path": "work"}},
    {"name": "finish", "arguments": {"summary": "done"}},
]

EXPECTED_TOOL_NAMES = [
    "list_files",
    "read_file",
    "write_file",
    "delete_file",
    "check_import",
    "run_scratch_tests",
    "finish",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_generator_stand_in(repo_root, log_dir):
    gen_log = str(log_dir / "generator.log")
    lines = [
        "import json",
        "import os",
        "from dataclasses import dataclass, field",
        "",
        "LOG = " + repr(gen_log),
        "",
        "",
        "def _log(name, payload):",
        "    with open(LOG, 'a') as f:",
        "        f.write(json.dumps([name, payload], default=str) + '\\n')",
        "",
        "",
        "@dataclass",
        "class GenerationResult:",
        "    component_id: str = ''",
        "    spec_bundle_hash: str = ''",
        "    model: str = ''",
        "    prompt_version: str = ''",
        "    cache_hit: bool = False",
        "    files: dict = field(default_factory=dict)",
        "    model_call_error: object = None",
        "    refused: object = None",
        "    retry_feedback: object = None",
        "    mode: str = 'single'",
        "    transcript_sha256: object = None",
        "    turns: int = 1",
        "    tool_calls: int = 0",
        "    isolation: object = None",
        "",
        "",
        "def check_write_allowed(bundle, repo_root=None):",
        "    return None",
        "",
        "",
        "def render_prompt_sections(bundle, retry_feedback=None):",
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]",
        "",
        "",
        "def write_files(component_id, files, repo_root=None):",
        "    _log('write_files', {'component_id': component_id, 'files': files, 'repo_root': str(repo_root)})",
        "",
        "",
        "def check_assets(component_id, files, repo_root=None):",
        "    _log('check_assets', {'component_id': component_id, 'files': files, 'repo_root': str(repo_root)})",
        "    for content in files.values():",
        "        if 'bad' in content:",
        "            return ('malformed_layout', ['static/app.txt: bad'])",
        "    return (None, [])",
        "",
        "",
        "def check_asset_environment(component_id, repo_root=None):",
        "    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), 'NO_ENV')):",
        "        return ('environment', ['fake needs fakeprog >= 2'])",
        "    return (None, [])",
        "",
    ]
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def write_loop_stand_in(repo_root, log_dir):
    args_log = str(log_dir / "loop_args.json")
    results_log = str(log_dir / "loop_results.json")
    script_path = str(log_dir / "script.json")
    lines = [
        "import json",
        "from dataclasses import dataclass, field, asdict",
        "",
        "ARGS_LOG = " + repr(args_log),
        "RESULTS_LOG = " + repr(results_log),
        "SCRIPT = " + repr(script_path),
        "",
        "",
        "class ToolUseUnsupported(Exception):",
        "    pass",
        "",
        "",
        "@dataclass",
        "class ToolLoopResult:",
        "    text: str = ''",
        "    transcript: list = field(default_factory=list)",
        "    turns: int = 0",
        "    tool_calls: int = 0",
        "    stop: str = 'end_turn'",
        "    model_call_error: object = None",
        "",
        "    def to_dict(self):",
        "        return asdict(self)",
        "",
        "",
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,",
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,",
        "                  claude_command='claude'):",
        "    record = {",
        "        'system': system,",
        "        'prompt': prompt,",
        "        'model': model,",
        "        'tools': tools,",
        "        'max_turns': max_turns,",
        "        'max_tool_calls': max_tool_calls,",
        "        'wall_seconds': wall_seconds,",
        "        'repo_root': None if repo_root is None else str(repo_root),",
        "        'claude_command': claude_command,",
        "    }",
        "    with open(ARGS_LOG, 'w') as f:",
        "        f.write(json.dumps(record, default=str))",
        "    with open(SCRIPT) as f:",
        "        script = json.load(f)",
        "    results = []",
        "    for step in script:",
        "        text, is_error = execute(step['name'], step['arguments'])",
        "        results.append([step['name'], step['arguments'], text, bool(is_error)])",
        "        with open(RESULTS_LOG, 'w') as f:",
        "            f.write(json.dumps(results))",
        "    return ToolLoopResult(text='Done.', transcript=[], turns=len(script),",
        "                          tool_calls=len(script), stop='end_turn', model_call_error=None)",
        "",
    ]
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
    Path(script_path).write_text(json.dumps(SCRIPT), encoding="utf-8")


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }


def setup_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    write_generator_stand_in(repo_root, log_dir)
    write_loop_stand_in(repo_root, log_dir)
    return repo_root, log_dir


def run(repo_root, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    return agentic_generator.generate_agentic(
        make_bundle(), "m", repo_root=repo_root, max_turns=7
    )


def read_args(log_dir):
    return json.loads((log_dir / "loop_args.json").read_text(encoding="utf-8"))


def read_results(log_dir):
    return json.loads((log_dir / "loop_results.json").read_text(encoding="utf-8"))


def test_ac_agent_002_sandbox_layout_tools_and_prompt(tmp_path, monkeypatch):
    repo_root, log_dir = setup_repo(tmp_path)

    run(repo_root, monkeypatch)

    results = read_results(log_dir)
    assert len(results) == 6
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

    args = read_args(log_dir)
    tool_names = [t["name"] for t in args["tools"]]
    assert tool_names == EXPECTED_TOOL_NAMES
    assert len(args["tools"]) == 7
    assert args["max_turns"] == 7
    assert args["model"] == "m"

    system = args["system"]
    assert "work/" in system
    assert "scratch/" in system
    assert "widget_maker.py" in system
    assert "finish" in system

    prompt = args["prompt"]
    assert "bundle/01-spec.md" in prompt
    assert "bundle/02-component-interface.md" in prompt


def test_ac_agent_002_system_text_names_declared_asset(tmp_path, monkeypatch):
    repo_root, log_dir = setup_repo(tmp_path)
    component_md = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    component_md.parent.mkdir(parents=True, exist_ok=True)
    component_md.write_text(
        "---\n"
        + "id: comp-widget-maker\n"
        + "title: Widget Maker\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "sealed: true\n"
        + "source_path: legacy/widget-maker/\n"
        + "assets: [fake:static/app.txt]\n"
        + "---\n"
        + "\n"
        + "# Widget Maker\n"
        + "\n"
        + "Makes widgets.\n",
        encoding="utf-8",
    )

    run(repo_root, monkeypatch)

    args = read_args(log_dir)
    system = args["system"]
    assert "static/app.txt" in system
    assert "work/" in system
    assert "scratch/" in system
    assert "widget_maker.py" in system
    assert "finish" in system