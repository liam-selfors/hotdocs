# hotdocs-criterion: sha256:6ce7840489b59b0016f349dc603981e0571a235af41b75bbcf87e769108ef169
import os
import tempfile
from pathlib import Path

import pytest

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generator_source(refusal, log_path):
    lines = [
        "import dataclasses",
        "import json",
        "from pathlib import Path",
        "",
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def _log(entry):",
        "    with open(LOG, 'a', encoding='utf-8') as fh:",
        "        fh.write(json.dumps(entry, default=str) + '\\n')",
        "",
        "",
        "@dataclasses.dataclass",
        "class GenerationResult:",
        "    component_id: str = ''",
        "    spec_bundle_hash: str = ''",
        "    model: str = ''",
        "    prompt_version: str = ''",
        "    cache_hit: bool = False",
        "    files: dict = dataclasses.field(default_factory=dict)",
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
        "    _log(['check_write_allowed', bundle['component_id'], str(repo_root)])",
        "    return " + repr(refusal),
        "",
        "",
        "def render_prompt_sections(bundle, retry_feedback=None):",
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]",
        "",
        "",
        "def write_files(component_id, files, repo_root=None):",
        "    _log(['write_files', component_id, files, str(repo_root)])",
        "",
        "",
        "def check_assets(component_id, files, repo_root=None):",
        "    _log(['check_assets', component_id, files, str(repo_root)])",
        "    for content in files.values():",
        "        if 'bad' in content:",
        "            return ('malformed_layout', ['static/app.txt: bad'])",
        "    return (None, [])",
        "",
        "",
        "def check_asset_environment(component_id, repo_root=None):",
        "    _log(['check_asset_environment', component_id, str(repo_root)])",
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():",
        "        return ('environment', ['fake needs fakeprog >= 2'])",
        "    return (None, [])",
        "",
    ]
    return "\n".join(lines)


def _loop_source(log_path, script_path, results_path):
    lines = [
        "import json",
        "import os",
        "import types",
        "",
        "LOG = " + repr(str(log_path)),
        "SCRIPT = " + repr(str(script_path)),
        "RESULTS = " + repr(str(results_path)),
        "",
        "",
        "def run_tool_loop(system, prompt, model, tools, execute, *,",
        "                  max_turns=40, max_tool_calls=120, wall_seconds=1800.0,",
        "                  repo_root=None, claude_command='claude'):",
        "    with open(LOG, 'a', encoding='utf-8') as fh:",
        "        fh.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,",
        "                             'tools': tools, 'max_turns': max_turns,",
        "                             'max_tool_calls': max_tool_calls,",
        "                             'wall_seconds': wall_seconds,",
        "                             'repo_root': str(repo_root),",
        "                             'claude_command': claude_command}, default=str) + '\\n')",
        "    steps = []",
        "    if os.path.exists(SCRIPT):",
        "        with open(SCRIPT, encoding='utf-8') as fh:",
        "            steps = json.load(fh)",
        "    calls = 0",
        "    for step in steps:",
        "        name = step[0]",
        "        arguments = step[1]",
        "        text, is_error = execute(name, arguments)",
        "        calls += 1",
        "        with open(RESULTS, 'a', encoding='utf-8') as fh:",
        "            fh.write(json.dumps([name, arguments, text, is_error]) + '\\n')",
        "    return types.SimpleNamespace(text='done', transcript=[], turns=1,",
        "                                 tool_calls=calls, stop='end_turn',",
        "                                 model_call_error=None)",
        "",
    ]
    return "\n".join(lines)


def _setup(tmp_path, monkeypatch, refusal):
    repo_root = tmp_path / "repo"
    gen_dir = repo_root / "gen" / "generator"
    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    gen_dir.mkdir(parents=True)
    loop_dir.mkdir(parents=True)
    loop_log = tmp_path / "loop.log"
    (gen_dir / "generator.py").write_text(
        _generator_source(refusal, tmp_path / "generator.log"), encoding="utf-8"
    )
    (loop_dir / "llm_tool_endpoint.py").write_text(
        _loop_source(loop_log, tmp_path / "script.json", tmp_path / "results.log"),
        encoding="utf-8",
    )
    fresh_tmp = tmp_path / "systmp"
    fresh_tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(fresh_tmp))
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    return repo_root, loop_log


def _bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:x",
        "hint_code": None,
    }


def _loop_called(loop_log):
    return loop_log.exists() and loop_log.read_text(encoding="utf-8").strip() != ""


def test_ac_agent_001_sealed_component_refused(tmp_path, monkeypatch):
    repo_root, loop_log = _setup(tmp_path, monkeypatch, "sealed-component")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    assert field(result, "refused") == "sealed-component"
    assert field(result, "mode") == "agentic"
    assert field(result, "turns") == 0
    assert not _loop_called(loop_log)
    tmpdir = Path(tempfile.gettempdir())
    leftovers = [
        p.name for p in tmpdir.iterdir()
        if p.is_dir() and p.name.startswith("hotdocs-agent-")
    ]
    assert leftovers == []


def test_ac_agent_001_environment_error(tmp_path, monkeypatch):
    repo_root, loop_log = _setup(tmp_path, monkeypatch, None)
    (repo_root / "NO_ENV").write_text("", encoding="utf-8")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=repo_root)

    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "fake needs fakeprog >= 2",
    }
    assert field(result, "turns") == 0
    assert not _loop_called(loop_log)