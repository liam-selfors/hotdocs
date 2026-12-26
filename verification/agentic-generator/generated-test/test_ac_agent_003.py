# hotdocs-criterion: sha256:6d25f6b85fb0cd0d3854316e26286efac70e6736e65f3e22ae038ec587c249b5
import json
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SOURCE = (
    "import json\n"
    "from dataclasses import dataclass, field\n"
    "from pathlib import Path\n"
    "\n"
    "_ROOT = Path(__file__).resolve().parents[2]\n"
    "\n"
    "\n"
    "def _log(name, record):\n"
    "    with open(_ROOT / name, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(record, default=str) + '\\n')\n"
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
    "    _log('write_files.log', [component_id, files, str(repo_root)])\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _log('check_assets.log', [component_id, files, str(repo_root)])\n"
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


LOOP_SOURCE = (
    "import json\n"
    "from dataclasses import dataclass, field\n"
    "from pathlib import Path\n"
    "\n"
    "_ROOT = Path(__file__).resolve().parents[2]\n"
    "\n"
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
    "        return {'text': self.text, 'transcript': self.transcript,\n"
    "                'turns': self.turns, 'tool_calls': self.tool_calls,\n"
    "                'stop': self.stop, 'model_call_error': self.model_call_error}\n"
    "\n"
    "\n"
    "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
    "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
    "                  claude_command='claude'):\n"
    "    with open(_ROOT / 'loop_args.json', 'w', encoding='utf-8') as fh:\n"
    "        json.dump({'system': system, 'prompt': prompt, 'model': model,\n"
    "                   'tools': tools, 'max_turns': max_turns,\n"
    "                   'max_tool_calls': max_tool_calls,\n"
    "                   'wall_seconds': wall_seconds,\n"
    "                   'repo_root': str(repo_root),\n"
    "                   'claude_command': claude_command}, fh, default=str)\n"
    "    script = json.loads((_ROOT / 'script.json').read_text(encoding='utf-8'))\n"
    "    count = 0\n"
    "    for step in script:\n"
    "        name = step[0]\n"
    "        arguments = step[1]\n"
    "        text, is_error = execute(name, arguments)\n"
    "        count += 1\n"
    "        with open(_ROOT / 'loop_results.jsonl', 'a', encoding='utf-8') as fh:\n"
    "            fh.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
    "    return ToolLoopResult(text='done', transcript=[], turns=1,\n"
    "                          tool_calls=count, stop='end_turn',\n"
    "                          model_call_error=None)\n"
)


def test_ac_agent_003(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    (repo_root / "gen" / "generator").mkdir(parents=True)
    (repo_root / "gen" / "llm-tool-endpoint").mkdir(parents=True)
    (repo_root / "gen" / "generator" / "generator.py").write_text(
        GENERATOR_SOURCE, encoding="utf-8"
    )
    (repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py").write_text(
        LOOP_SOURCE, encoding="utf-8"
    )

    script = [
        ["write_file", {"path": "work/a.py", "content": "x = 1"}],
        ["read_file", {"path": "work/a.py"}],
        ["read_file", {"path": "/etc/hosts"}],
        ["read_file", {"path": "work/../bundle/01-spec.md"}],
        ["read_file", {"path": "secrets/k"}],
        ["write_file", {"path": "work/big.py", "content": "a" * 524289}],
        ["delete_file", {"path": "work/a.py"}],
        ["read_file", {"path": "work/a.py"}],
        ["shell", {}],
        ["read_file", {}],
        ["finish", {"summary": "done"}],
        ["write_file", {"path": "work/b.py"}],
    ]
    (repo_root / "script.json").write_text(json.dumps(script), encoding="utf-8")

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(bundle, "anthropic:claude-test", repo_root=repo_root)

    results_path = repo_root / "loop_results.jsonl"
    assert results_path.is_file(), "the loop stand-in never ran"
    lines = [line for line in results_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    results = [json.loads(line) for line in lines]
    assert len(results) == 12, results

    texts = [r[2] for r in results]
    errors = [r[3] for r in results]

    # 1: write
    assert texts[0] == "wrote work/a.py"
    assert errors[0] is False
    # 2: read back
    assert texts[1] == "x = 1"
    assert errors[1] is False
    # 3-5: path rules
    for i in (2, 3, 4):
        assert errors[i] is True, (i, texts[i])
        assert texts[i].startswith("path not allowed:"), (i, texts[i])
    # 6: size limit
    assert errors[5] is True
    assert "524288" in texts[5], texts[5]
    assert "limit" in texts[5], texts[5]
    # 7: delete
    assert texts[6] == "deleted work/a.py"
    assert errors[6] is False
    # 8: read of a deleted file is an error
    assert errors[7] is True, texts[7]
    # 9: unknown tool
    assert errors[8] is True
    assert texts[8].startswith("bad call:"), texts[8]
    # 10: missing argument
    assert errors[9] is True
    assert texts[9].startswith("bad call:"), texts[9]
    # 11: finish
    assert texts[10] == "finished"
    assert errors[10] is False
    # 12: after finish
    assert texts[11] == "already finished"
    assert errors[11] is True