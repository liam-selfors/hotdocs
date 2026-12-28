# hotdocs-criterion: sha256:10ff8a3e3fff7dcd466947dd2ee7929fd69bb3861431692ba494911ac0ad52d9
import json
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SCRIPT_STEPS = [
    {"name": "list_files", "arguments": {"path": "bundle"}},
    {"name": "read_file", "arguments": {"path": "bundle/01-spec.md"}},
    {"name": "read_file", "arguments": {"path": "bundle/02-component-interface.md"}},
    {"name": "write_file", "arguments": {"path": "bundle/x.md", "content": "x"}},
    {"name": "list_files", "arguments": {"path": "work"}},
    {"name": "finish", "arguments": {"summary": "done"}},
]


def write_generator_stand_in(repo_root, logs):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "import json",
        "from dataclasses import dataclass, field",
        "from pathlib import Path",
        "",
        "WRITE_LOG = " + repr(str(logs / "write_files.log")),
        "ASSETS_LOG = " + repr(str(logs / "check_assets.log")),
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
        "def check_write_allowed(bundle, repo_root=None):",
        "    return None",
        "",
        "def render_prompt_sections(bundle, retry_feedback=None):",
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]",
        "",
        "def write_files(component_id, files, repo_root=None):",
        "    with open(WRITE_LOG, 'a', encoding='utf-8') as f:",
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')",
        "",
        "def check_assets(component_id, files, repo_root=None):",
        "    with open(ASSETS_LOG, 'a', encoding='utf-8') as f:",
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')",
        "    if any('bad' in content for content in files.values()):",
        "        return ('malformed_layout', ['static/app.txt: bad'])",
        "    return (None, [])",
        "",
        "def check_asset_environment(component_id, repo_root=None):",
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():",
        "        return ('environment', ['fake needs fakeprog >= 2'])",
        "    return (None, [])",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_loop_stand_in(repo_root, logs, script_path):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "import json",
        "from types import SimpleNamespace",
        "",
        "ARGS_LOG = " + repr(str(logs / "loop_args.log")),
        "RESULTS_LOG = " + repr(str(logs / "loop_results.log")),
        "SCRIPT = " + repr(str(script_path)),
        "",
        "def _name(tool):",
        "    return tool['name'] if isinstance(tool, dict) else getattr(tool, 'name')",
        "",
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,",
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,",
        "                  claude_command='claude'):",
        "    record = {",
        "        'system': system,",
        "        'prompt': prompt,",
        "        'model': model,",
        "        'tools': [_name(t) for t in tools],",
        "        'max_turns': max_turns,",
        "        'max_tool_calls': max_tool_calls,",
        "        'wall_seconds': wall_seconds,",
        "        'repo_root': None if repo_root is None else str(repo_root),",
        "        'claude_command': claude_command,",
        "    }",
        "    with open(ARGS_LOG, 'a', encoding='utf-8') as f:",
        "        f.write(json.dumps(record) + '\\n')",
        "    with open(SCRIPT, encoding='utf-8') as f:",
        "        steps = json.load(f)",
        "    count = 0",
        "    for step in steps:",
        "        text, is_error = execute(step['name'], step['arguments'])",
        "        count += 1",
        "        with open(RESULTS_LOG, 'a', encoding='utf-8') as f:",
        "            f.write(json.dumps([step['name'], step['arguments'], text, bool(is_error)]) + '\\n')",
        "    return SimpleNamespace(text='done', transcript=[], turns=1, tool_calls=count,",
        "                           stop='end_turn', model_call_error=None)",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def setup_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps(SCRIPT_STEPS), encoding="utf-8")
    write_generator_stand_in(repo_root, logs)
    write_loop_stand_in(repo_root, logs, script_path)
    return repo_root, logs


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def run_generation(monkeypatch, repo_root):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    return agentic_generator.generate_agentic(make_bundle(), "m", repo_root=repo_root, max_turns=7)


def test_ac_agent_002_sandbox_tools_system_and_prompt(tmp_path, monkeypatch):
    repo_root, logs = setup_repo(tmp_path)

    run_generation(monkeypatch, repo_root)

    results = read_jsonl(logs / "loop_results.log")
    assert len(results) == 6
    texts = [r[2] for r in results]
    errors = [r[3] for r in results]

    assert texts[0] == "bundle/01-spec.md\nbundle/02-component-interface.md"
    assert errors[0] is False
    assert texts[1] == "SPEC TEXT"
    assert errors[1] is False
    assert texts[2] == "IFACE TEXT"
    assert errors[2] is False
    assert errors[3] is True
    assert texts[3].startswith("path not allowed:")
    assert texts[4] == ""
    assert errors[4] is False
    assert texts[5] == "finished"
    assert errors[5] is False

    calls = read_jsonl(logs / "loop_args.log")
    assert len(calls) == 1
    call = calls[0]
    assert call["tools"] == [
        "list_files",
        "read_file",
        "write_file",
        "delete_file",
        "check_import",
        "run_scratch_tests",
        "finish",
    ]
    assert call["max_turns"] == 7
    system = call["system"]
    assert "work/" in system
    assert "scratch/" in system
    assert "widget_maker.py" in system
    assert "finish" in system
    prompt = call["prompt"]
    assert "bundle/01-spec.md" in prompt
    assert "bundle/02-component-interface.md" in prompt


def test_ac_agent_002_system_names_declared_asset(tmp_path, monkeypatch):
    repo_root, logs = setup_repo(tmp_path)
    component_md = repo_root / "specs" / "components" / "widget-maker" / "component.md"
    component_md.parent.mkdir(parents=True, exist_ok=True)
    component_md.write_text(
        "---\n"
        "id: comp-widget-maker\n"
        "title: Widget Maker\n"
        "status: draft\n"
        "owners: [team]\n"
        "sealed: true\n"
        "source_path: legacy/widget-maker/\n"
        "assets: [fake:static/app.txt]\n"
        "---\n"
        "\n"
        "# Widget Maker\n",
        encoding="utf-8",
    )

    run_generation(monkeypatch, repo_root)

    calls = read_jsonl(logs / "loop_args.log")
    assert len(calls) == 1
    system = calls[0]["system"]
    assert "static/app.txt" in system
    assert "work/" in system
    assert "scratch/" in system
    assert "widget_maker.py" in system
    assert "finish" in system