# hotdocs-criterion: sha256:044293c84932957ab0be3da29852ab36bd1ed5a8f35257ad0cf71110c36d0a06
import json
import os
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generator_source(log_dir):
    return (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "\n"
        "LOG_DIR = " + repr(str(log_dir)) + "\n"
        "\n"
        "\n"
        "def _log(name, obj):\n"
        "    with open(os.path.join(LOG_DIR, name), 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(obj, default=str) + '\\n')\n"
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
        "    _log('write_files.log', [component_id, files, None if repo_root is None else str(repo_root)])\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    _log('check_assets.log', [component_id, files, None if repo_root is None else str(repo_root)])\n"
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


def _loop_source(log_dir, script_path):
    return (
        "import json\n"
        "import os\n"
        "\n"
        "LOG_DIR = " + repr(str(log_dir)) + "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "\n"
        "\n"
        "def _log(name, obj):\n"
        "    with open(os.path.join(LOG_DIR, name), 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(obj, default=str) + '\\n')\n"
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
        "        return {'text': self.text, 'transcript': self.transcript, 'turns': self.turns,\n"
        "                'tool_calls': self.tool_calls, 'stop': self.stop,\n"
        "                'model_call_error': self.model_call_error}\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    _log('loop_args.log', {'system': system, 'prompt': prompt, 'model': model,\n"
        "                           'tools': [t.get('name') for t in tools],\n"
        "                           'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
        "                           'wall_seconds': wall_seconds, 'repo_root': repo_root,\n"
        "                           'claude_command': claude_command})\n"
        "    with open(SCRIPT, encoding='utf-8') as fh:\n"
        "        steps = json.load(fh)\n"
        "    count = 0\n"
        "    for step in steps:\n"
        "        name = step['name']\n"
        "        arguments = step['arguments']\n"
        "        text, is_error = execute(name, arguments)\n"
        "        count += 1\n"
        "        _log('steps.log', [name, arguments, text, is_error])\n"
        "    transcript = [{'role': 'user', 'content': 'go'}, {'role': 'assistant', 'content': 'done'}]\n"
        "    return ToolLoopResult('done', transcript, 2, count, 'end_turn', None)\n"
    )


def _setup(tmp_path, monkeypatch, app_content):
    repo = tmp_path / "repo"
    logs = tmp_path / "logs"
    repo.mkdir()
    logs.mkdir()
    (repo / "gen" / "generator").mkdir(parents=True)
    (repo / "gen" / "llm-tool-endpoint").mkdir(parents=True)
    script = tmp_path / "script.json"
    script.write_text(
        json.dumps(
            [
                {"name": "write_file", "arguments": {"path": "work/widget_maker.py", "content": "A = 1"}},
                {"name": "write_file", "arguments": {"path": "work/static/app.txt", "content": app_content}},
                {"name": "finish", "arguments": {"summary": "done"}},
            ]
        ),
        encoding="utf-8",
    )
    (repo / "gen" / "generator" / "generator.py").write_text(_generator_source(logs), encoding="utf-8")
    (repo / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py").write_text(
        _loop_source(logs, script), encoding="utf-8"
    )
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    bundle = {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }
    return repo, logs, bundle


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _assert_steps_ok(logs):
    steps = _read_log(logs / "steps.log")
    assert len(steps) == 3, steps
    for name, arguments, text, is_error in steps:
        assert is_error is False, (name, arguments, text)


def test_check_assets_error_is_returned_and_nothing_written(tmp_path, monkeypatch):
    repo, logs, bundle = _setup(tmp_path, monkeypatch, "bad")

    result = agentic_generator.generate_agentic(bundle, "m", repo_root=repo)

    _assert_steps_ok(logs)
    assert field(result, "model_call_error") == {
        "category": "malformed_layout",
        "message": "static/app.txt: bad",
    }
    assert field(result, "files") == {}
    assert field(result, "mode") == "agentic"
    assert _read_log(logs / "write_files.log") == []

    calls = _read_log(logs / "check_assets.log")
    assert len(calls) == 1, calls
    component_id, files, root = calls[0]
    assert component_id == "comp-widget-maker"
    assert files == {"widget_maker.py": "A = 1", "static/app.txt": "bad"}
    assert root is not None
    assert Path(root).resolve() == repo.resolve()


def test_clean_candidate_is_returned_and_written_once(tmp_path, monkeypatch):
    repo, logs, bundle = _setup(tmp_path, monkeypatch, "ok")

    result = agentic_generator.generate_agentic(bundle, "m", repo_root=repo)

    _assert_steps_ok(logs)
    expected = {"widget_maker.py": "A = 1", "static/app.txt": "ok"}
    assert field(result, "files") == expected
    assert field(result, "model_call_error") is None

    writes = _read_log(logs / "write_files.log")
    assert len(writes) == 1, writes
    component_id, files, root = writes[0]
    assert component_id == "comp-widget-maker"
    assert files == expected
    assert root is not None
    assert Path(root).resolve() == repo.resolve()