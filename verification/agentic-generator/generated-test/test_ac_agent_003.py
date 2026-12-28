# hotdocs-criterion: sha256:daf06717a460ba5a1b6473e4b4267b4881d0f9522668aeb604212ceba86294d3
import json
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_generator_stand_in(repo_root, log_dir):
    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True, exist_ok=True)
    write_log = str(log_dir / "write_files.log")
    assets_log = str(log_dir / "check_assets.log")
    source = (
        "import dataclasses\n"
        "import json\n"
        "import os\n"
        "\n"
        "WRITE_LOG = " + repr(write_log) + "\n"
        "ASSETS_LOG = " + repr(assets_log) + "\n"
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
        "    with open(WRITE_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'component_id': component_id, 'files': files,\n"
        "                            'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'component_id': component_id, 'files': files,\n"
        "                            'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
        "    for content in files.values():\n"
        "        if 'bad' in content:\n"
        "            return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), 'NO_ENV')):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    (gen_dir / "generator.py").write_text(source, encoding="utf-8")


def _write_loop_stand_in(repo_root, script_path, results_log, calls_log):
    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "RESULTS_LOG = " + repr(str(results_log)) + "\n"
        "CALLS_LOG = " + repr(str(calls_log)) + "\n"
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
        "def _name(tool):\n"
        "    return tool['name'] if isinstance(tool, dict) else getattr(tool, 'name')\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(CALLS_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'model': model, 'tools': [_name(t) for t in tools],\n"
        "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds,\n"
        "                            'claude_command': claude_command}) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as f:\n"
        "        steps = json.load(f)\n"
        "    count = 0\n"
        "    for step in steps:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        count += 1\n"
        "        args = dict(step['arguments'])\n"
        "        if isinstance(args.get('content'), str) and len(args['content']) > 100:\n"
        "            args['content'] = '<%d chars>' % len(args['content'])\n"
        "        with open(RESULTS_LOG, 'a', encoding='utf-8') as f:\n"
        "            f.write(json.dumps({'name': step['name'], 'arguments': args,\n"
        "                                'text': text, 'is_error': is_error}) + '\\n')\n"
        "    return ToolLoopResult('done', [], 1, count, 'end_turn', None)\n"
    )
    (loop_dir / "llm_tool_endpoint.py").write_text(source, encoding="utf-8")


def test_ac_agent_003_tools_follow_sandbox_rules_in_order(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()

    script_path = log_dir / "script.json"
    results_log = log_dir / "results.log"
    calls_log = log_dir / "loop_calls.log"

    steps = [
        {"name": "write_file", "arguments": {"path": "work/a.py", "content": "x = 1"}},
        {"name": "read_file", "arguments": {"path": "work/a.py"}},
        {"name": "read_file", "arguments": {"path": "/etc/hosts"}},
        {"name": "read_file", "arguments": {"path": "work/../bundle/01-spec.md"}},
        {"name": "read_file", "arguments": {"path": "secrets/k"}},
        {"name": "write_file", "arguments": {"path": "work/big.py", "content": "a" * 524289}},
        {"name": "delete_file", "arguments": {"path": "work/a.py"}},
        {"name": "read_file", "arguments": {"path": "work/a.py"}},
        {"name": "shell", "arguments": {}},
        {"name": "read_file", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
        {"name": "write_file", "arguments": {"path": "work/b.py"}},
    ]
    script_path.write_text(json.dumps(steps), encoding="utf-8")

    _write_generator_stand_in(repo_root, log_dir)
    _write_loop_stand_in(repo_root, script_path, results_log, calls_log)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(bundle, "anthropic:fake-model", repo_root=repo_root)

    assert calls_log.is_file(), "the loop stand-in was never called"
    assert len([l for l in calls_log.read_text(encoding="utf-8").splitlines() if l.strip()]) == 1

    records = [
        json.loads(line)
        for line in results_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(records) == 12, records

    def result(i):
        return records[i]["text"], bool(records[i]["is_error"])

    assert result(0) == ("wrote work/a.py", False)
    assert result(1) == ("x = 1", False)

    for i in (2, 3, 4):
        text, is_error = result(i)
        assert is_error is True, records[i]
        assert text.startswith("path not allowed:"), records[i]

    text, is_error = result(5)
    assert is_error is True, records[5]
    assert "524288" in text, records[5]

    assert result(6) == ("deleted work/a.py", False)

    text, is_error = result(7)
    assert is_error is True, records[7]

    for i in (8, 9):
        text, is_error = result(i)
        assert is_error is True, records[i]
        assert text.startswith("bad call:"), records[i]

    assert result(10) == ("finished", False)
    assert result(11) == ("already finished", True)