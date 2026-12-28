# hotdocs-criterion: sha256:08942557157840b1f8f21e0549c07ea962e0096d6f63977a68777fd93bb7c0d9
import json
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generator_source(write_log, assets_log):
    return (
        "import dataclasses\n"
        "import json\n"
        "import os\n"
        "\n"
        "WRITE_LOG = " + repr(str(write_log)) + "\n"
        "ASSETS_LOG = " + repr(str(assets_log)) + "\n"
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
        "def _record(path, component_id, files, repo_root):\n"
        "    entry = {\n"
        "        'component_id': component_id,\n"
        "        'files': dict(files),\n"
        "        'repo_root': None if repo_root is None else str(repo_root),\n"
        "    }\n"
        "    with open(path, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry, sort_keys=True) + '\\n')\n"
        "\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    _record(WRITE_LOG, component_id, files, repo_root)\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    _record(ASSETS_LOG, component_id, files, repo_root)\n"
        "    if any('bad' in content for content in files.values()):\n"
        "        return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), 'NO_ENV')):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )


def _loop_source(script_path, args_log, steps_log):
    return (
        "import dataclasses\n"
        "import json\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "ARGS_LOG = " + repr(str(args_log)) + "\n"
        "STEPS_LOG = " + repr(str(steps_log)) + "\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class ToolLoopResult:\n"
        "    text: str = ''\n"
        "    transcript: list = dataclasses.field(default_factory=list)\n"
        "    turns: int = 0\n"
        "    tool_calls: int = 0\n"
        "    stop: str = 'end_turn'\n"
        "    model_call_error: object = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return dataclasses.asdict(self)\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(ARGS_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({\n"
        "            'model': model,\n"
        "            'tools': [t.get('name') for t in tools],\n"
        "            'max_turns': max_turns,\n"
        "            'max_tool_calls': max_tool_calls,\n"
        "            'repo_root': None if repo_root is None else str(repo_root),\n"
        "        }) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as fh:\n"
        "        steps = json.load(fh)\n"
        "    transcript = [{'role': 'user', 'content': prompt}]\n"
        "    calls = 0\n"
        "    for step in steps:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        calls += 1\n"
        "        with open(STEPS_LOG, 'a', encoding='utf-8') as fh:\n"
        "            fh.write(json.dumps([step['name'], step['arguments'], text, bool(is_error)]) + '\\n')\n"
        "        transcript.append({'role': 'tool', 'name': step['name'],\n"
        "                           'arguments': step['arguments'], 'text': text,\n"
        "                           'is_error': bool(is_error)})\n"
        "    transcript.append({'role': 'assistant', 'content': 'done'})\n"
        "    return ToolLoopResult(text='done', transcript=transcript, turns=len(steps) + 1,\n"
        "                          tool_calls=calls, stop='end_turn', model_call_error=None)\n"
    )


def _setup(tmp_path, app_content):
    logs = tmp_path / "logs"
    logs.mkdir()
    write_log = logs / "write_files.log"
    assets_log = logs / "check_assets.log"
    args_log = logs / "loop_args.log"
    steps_log = logs / "loop_steps.log"
    script_path = logs / "script.json"

    gen_dir = tmp_path / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(_generator_source(write_log, assets_log), encoding="utf-8")

    loop_dir = tmp_path / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        _loop_source(script_path, args_log, steps_log), encoding="utf-8"
    )

    script = [
        {"name": "write_file", "arguments": {"path": "work/widget_maker.py", "content": "A = 1"}},
        {"name": "write_file", "arguments": {"path": "work/static/app.txt", "content": app_content}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path.write_text(json.dumps(script), encoding="utf-8")

    return {
        "write_log": write_log,
        "assets_log": assets_log,
        "steps_log": steps_log,
    }


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def _check_steps(paths):
    steps = _read_log(paths["steps_log"])
    assert [s[0] for s in steps] == ["write_file", "write_file", "finish"], steps
    for name, _args, text, is_error in steps:
        assert is_error is False, (name, text)


def test_check_assets_error_is_returned_and_nothing_written(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    paths = _setup(tmp_path, "bad")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=tmp_path)

    _check_steps(paths)
    assert field(result, "model_call_error") == {
        "category": "malformed_layout",
        "message": "static/app.txt: bad",
    }
    assert field(result, "files") == {}
    assert field(result, "mode") == "agentic"

    assert _read_log(paths["write_log"]) == []

    calls = _read_log(paths["assets_log"])
    assert len(calls) == 1, calls
    call = calls[0]
    assert call["component_id"] == "comp-widget-maker"
    assert call["files"] == {"widget_maker.py": "A = 1", "static/app.txt": "bad"}
    assert call["repo_root"] is not None
    assert Path(call["repo_root"]).resolve() == tmp_path.resolve()


def test_passing_check_assets_writes_candidate_once(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    paths = _setup(tmp_path, "ok")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=tmp_path)

    _check_steps(paths)
    expected = {"widget_maker.py": "A = 1", "static/app.txt": "ok"}
    assert field(result, "model_call_error") is None
    assert field(result, "files") == expected
    assert field(result, "mode") == "agentic"

    asset_calls = _read_log(paths["assets_log"])
    assert len(asset_calls) == 1, asset_calls
    assert asset_calls[0]["files"] == expected

    writes = _read_log(paths["write_log"])
    assert len(writes) == 1, writes
    write = writes[0]
    assert write["component_id"] == "comp-widget-maker"
    assert write["files"] == expected
    assert write["repo_root"] is not None
    assert Path(write["repo_root"]).resolve() == tmp_path.resolve()