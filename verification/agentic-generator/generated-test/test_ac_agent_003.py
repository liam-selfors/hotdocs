# hotdocs-criterion: sha256:1de43e865d1121efb472c941ed999729fd8f41d65d9f067b9066f1a5ed0c0441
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
    no_env = str(repo_root / "NO_ENV")
    src = (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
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
        "    with open(" + repr(write_log) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(" + repr(assets_log) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "    for content in files.values():\n"
        "        if 'bad' in content:\n"
        "            return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if os.path.exists(" + repr(no_env) + "):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    (gen_dir / "generator.py").write_text(src, encoding="utf-8")


def _write_loop_stand_in(repo_root, log_dir, script_path):
    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True, exist_ok=True)
    args_log = str(log_dir / "loop_args.log")
    results_log = str(log_dir / "loop_results.log")
    src = (
        "import json\n"
        "\n"
        "class _Result:\n"
        "    def __init__(self, text, transcript, turns, tool_calls, stop, model_call_error):\n"
        "        self.text = text\n"
        "        self.transcript = transcript\n"
        "        self.turns = turns\n"
        "        self.tool_calls = tool_calls\n"
        "        self.stop = stop\n"
        "        self.model_call_error = model_call_error\n"
        "    def to_dict(self):\n"
        "        return dict(text=self.text, transcript=self.transcript, turns=self.turns,\n"
        "                    tool_calls=self.tool_calls, stop=self.stop,\n"
        "                    model_call_error=self.model_call_error)\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(" + repr(args_log) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(dict(system=system, prompt=prompt, model=model,\n"
        "                 tools=tools, max_turns=max_turns, max_tool_calls=max_tool_calls,\n"
        "                 wall_seconds=wall_seconds, repo_root=str(repo_root),\n"
        "                 claude_command=claude_command)) + '\\n')\n"
        "    with open(" + repr(str(script_path)) + ", 'r', encoding='utf-8') as fh:\n"
        "        script = json.load(fh)\n"
        "    count = 0\n"
        "    for step in script:\n"
        "        name = step[0]\n"
        "        arguments = step[1]\n"
        "        text, is_error = execute(name, arguments)\n"
        "        count += 1\n"
        "        with open(" + repr(results_log) + ", 'a', encoding='utf-8') as fh:\n"
        "            fh.write(json.dumps([name, arguments, text, bool(is_error)]) + '\\n')\n"
        "    return _Result('done', [], 1, count, 'end_turn', None)\n"
    )
    (loop_dir / "llm_tool_endpoint.py").write_text(src, encoding="utf-8")


def test_ac_agent_003_tool_results_in_order(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    script_path = tmp_path / "script.json"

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
    script_path.write_text(json.dumps(script), encoding="utf-8")

    _write_generator_stand_in(repo_root, log_dir)
    _write_loop_stand_in(repo_root, log_dir, script_path)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(bundle, "claude-sonnet-5", None, repo_root=repo_root)

    results_log = log_dir / "loop_results.log"
    assert results_log.exists(), "loop stand-in never ran"
    records = [json.loads(line) for line in results_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(records) == 12, records

    results = [(r[2], r[3]) for r in records]

    assert results[0] == ("wrote work/a.py", False)
    assert results[1] == ("x = 1", False)

    for i in (2, 3, 4):
        text, is_error = results[i]
        assert is_error is True, (i, results[i])
        assert text.startswith("path not allowed:"), (i, text)

    text, is_error = results[5]
    assert is_error is True, text[:200]
    assert "524288" in text, text[:200]

    assert results[6] == ("deleted work/a.py", False)

    text, is_error = results[7]
    assert is_error is True, text

    for i in (8, 9):
        text, is_error = results[i]
        assert is_error is True, (i, text)
        assert text.startswith("bad call:"), (i, text)

    assert results[10] == ("finished", False)
    assert results[11] == ("already finished", True)