# hotdocs-criterion: sha256:63276adfc5e4a9d4582919a2c7ea8ef27bb4fe55a2cf29c881d4e79fa9f162d9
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_generator_stand_in(repo_root, logs):
    src = (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "\n"
        "WRITE_LOG = " + repr(str(logs / "write_files.log")) + "\n"
        "ASSETS_LOG = " + repr(str(logs / "check_assets.log")) + "\n"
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
        "    with open(WRITE_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "    if any('bad' in c for c in files.values()):\n"
        "        return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), 'NO_ENV')):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    d = repo_root / "gen" / "generator"
    d.mkdir(parents=True, exist_ok=True)
    (d / "generator.py").write_text(src)


def write_loop_stand_in(repo_root, logs, script_path):
    src = (
        "import json\n"
        "from dataclasses import dataclass, field, asdict\n"
        "\n"
        "CALLS_LOG = " + repr(str(logs / "loop_calls.log")) + "\n"
        "RESULTS_LOG = " + repr(str(logs / "loop_results.log")) + "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "\n"
        "@dataclass\n"
        "class ToolLoopResult:\n"
        "    text: str = ''\n"
        "    transcript: list = field(default_factory=list)\n"
        "    turns: int = 0\n"
        "    tool_calls: int = 0\n"
        "    stop: str = 'end_turn'\n"
        "    model_call_error: object = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return asdict(self)\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(CALLS_LOG, 'a') as f:\n"
        "        f.write(json.dumps({\n"
        "            'system': system, 'prompt': prompt, 'model': model,\n"
        "            'tools': tools, 'max_turns': max_turns,\n"
        "            'max_tool_calls': max_tool_calls, 'wall_seconds': wall_seconds,\n"
        "            'repo_root': None if repo_root is None else str(repo_root),\n"
        "            'claude_command': claude_command,\n"
        "        }) + '\\n')\n"
        "    with open(SCRIPT) as f:\n"
        "        script = json.load(f)\n"
        "    count = 0\n"
        "    for step in script:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        count += 1\n"
        "        with open(RESULTS_LOG, 'a') as f:\n"
        "            f.write(json.dumps([step['name'], step['arguments'], text, bool(is_error)]) + '\\n')\n"
        "    return ToolLoopResult(text='done', transcript=[], turns=1, tool_calls=count,\n"
        "                          stop='end_turn', model_call_error=None)\n"
    )
    d = repo_root / "gen" / "llm-tool-endpoint"
    d.mkdir(parents=True, exist_ok=True)
    (d / "llm_tool_endpoint.py").write_text(src)


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps(SCRIPT))
    write_generator_stand_in(repo_root, logs)
    write_loop_stand_in(repo_root, logs, script_path)
    return repo_root, logs


def make_bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
        "spec": "spec",
        "interface": "iface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "spec_bundle_parts": {},
    }


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def run_and_check(repo_root, logs, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    agentic_generator.generate_agentic(make_bundle(), "m", repo_root=repo_root, max_turns=7)

    calls = read_jsonl(logs / "loop_calls.log")
    assert len(calls) == 1
    call = calls[0]

    results = read_jsonl(logs / "loop_results.log")
    texts = [r[2] for r in results]
    assert len(texts) == 6
    assert texts[0] == "bundle/01-spec.md\nbundle/02-component-interface.md"
    assert texts[1] == "SPEC TEXT"
    assert texts[2] == "IFACE TEXT"
    assert texts[3].startswith("path not allowed:")
    assert results[3][3] is True
    assert texts[4] == ""
    assert texts[5] == "finished"

    names = [t["name"] for t in call["tools"]]
    assert names == [
        "list_files",
        "read_file",
        "write_file",
        "delete_file",
        "check_import",
        "run_scratch_tests",
        "finish",
    ]
    assert call["max_turns"] == 7
    assert call["model"] == "m"

    system = call["system"]
    for needle in ("work/", "scratch/", "widget_maker.py", "finish"):
        assert needle in system, needle

    prompt = call["prompt"]
    assert "bundle/01-spec.md" in prompt
    assert "bundle/02-component-interface.md" in prompt
    return call


def test_ac_agent_002_sandbox_tools_and_texts(tmp_path, monkeypatch):
    repo_root, logs = build_repo(tmp_path)
    run_and_check(repo_root, logs, monkeypatch)


def test_ac_agent_002_declared_asset_named_in_system(tmp_path, monkeypatch):
    repo_root, logs = build_repo(tmp_path)
    comp_dir = repo_root / "specs" / "components" / "widget-maker"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-widget-maker\n"
        "title: Widget Maker\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/widget-maker/\n"
        "assets: [fake:static/app.txt]\n"
        "---\n"
        "\n"
        "# Widget Maker\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Makes widgets.\n"
    )
    call = run_and_check(repo_root, logs, monkeypatch)
    assert "static/app.txt" in call["system"]