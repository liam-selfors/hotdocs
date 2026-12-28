# hotdocs-criterion: sha256:6274deb15ac73b5589fa473b2ff52401b112e5874fd1b55385237f6da610ab0d
import json
import os
from pathlib import Path

import agentic_generator


MARK = "AGENT_FIX_MARK"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


GENERATOR_BODY = (
    "import json\n"
    "from dataclasses import dataclass, field\n"
    "\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(entry, default=str) + '\\n')\n"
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
    "    _log({'call': 'write_files', 'component_id': component_id, 'files': files, 'repo_root': str(repo_root)})\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _log({'call': 'check_assets', 'component_id': component_id, 'files': files, 'repo_root': str(repo_root)})\n"
    "    for content in files.values():\n"
    "        if 'bad' in content:\n"
    "            return ('malformed_layout', ['static/app.txt: bad'])\n"
    "    return (None, [])\n"
    "\n"
    "\n"
    "def check_asset_environment(component_id, repo_root=None):\n"
    "    from pathlib import Path\n"
    "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
    "        return ('environment', ['fake needs fakeprog >= 2'])\n"
    "    return (None, [])\n"
)


LOOP_BODY = (
    "import json\n"
    "from dataclasses import dataclass, field, asdict\n"
    "\n"
    "\n"
    "@dataclass\n"
    "class ToolLoopResult:\n"
    "    text: str = ''\n"
    "    transcript: list = field(default_factory=list)\n"
    "    turns: int = 1\n"
    "    tool_calls: int = 0\n"
    "    stop: str = 'end_turn'\n"
    "    model_call_error: object = None\n"
    "\n"
    "    def to_dict(self):\n"
    "        return asdict(self)\n"
    "\n"
    "\n"
    "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
    "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
    "                  claude_command='claude'):\n"
    "    with open(ARGS_LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
    "                            'tools': tools, 'max_turns': max_turns,\n"
    "                            'max_tool_calls': max_tool_calls,\n"
    "                            'wall_seconds': wall_seconds,\n"
    "                            'repo_root': None if repo_root is None else str(repo_root),\n"
    "                            'claude_command': claude_command}, default=str) + '\\n')\n"
    "    with open(SCRIPT, encoding='utf-8') as f:\n"
    "        script = json.load(f)\n"
    "    state = {'count': 0, 'listing': ''}\n"
    "\n"
    "    def call(name, arguments):\n"
    "        text, is_error = execute(name, arguments)\n"
    "        state['count'] += 1\n"
    "        with open(CALLS_LOG, 'a', encoding='utf-8') as f:\n"
    "            f.write(json.dumps([name, arguments, text, bool(is_error)]) + '\\n')\n"
    "        return text, is_error\n"
    "\n"
    "    for step in script:\n"
    "        name = step['name']\n"
    "        if name == '__read_listed__':\n"
    "            for line in state['listing'].split('\\n'):\n"
    "                if line:\n"
    "                    call('read_file', {'path': line})\n"
    "            continue\n"
    "        text, is_error = call(name, step['arguments'])\n"
    "        if name == 'list_files' and not is_error:\n"
    "            state['listing'] = text\n"
    "    return ToolLoopResult(text='done', transcript=[{'role': 'user', 'content': prompt}],\n"
    "                          turns=1, tool_calls=state['count'], stop='end_turn',\n"
    "                          model_call_error=None)\n"
)


def test_ac_agent_014(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # Files the agent must never see.
    widget = repo_root / "specs" / "components" / "widget"
    _write(widget / "acceptance" / "AC-WIDGET-001.md", "AGENT_FIX_MARK = 1\n")
    _write(widget / "testing.md", "AGENT_FIX_MARK = 1\n")
    _write(widget / "acceptance" / "fixtures" / "helper.py", "AGENT_FIX_MARK = 1\n")

    # Generator stand-in.
    gen_log = tmp_path / "generator.log"
    _write(
        repo_root / "gen" / "generator" / "generator.py",
        "LOG = " + repr(str(gen_log)) + "\n" + GENERATOR_BODY,
    )

    # Loop stand-in.
    calls_log = tmp_path / "calls.log"
    args_log = tmp_path / "args.log"
    script_path = tmp_path / "script.json"
    _write(
        repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py",
        "CALLS_LOG = " + repr(str(calls_log)) + "\n"
        + "ARGS_LOG = " + repr(str(args_log)) + "\n"
        + "SCRIPT = " + repr(str(script_path)) + "\n"
        + LOOP_BODY,
    )

    forbidden_path = "../specs/components/widget/acceptance/fixtures/helper.py"
    scratch_test = "def test_f():\n    import hotdocs_fixtures\n"
    script = [
        {"name": "list_files", "arguments": {"path": "bundle"}},
        {"name": "__read_listed__"},
        {"name": "read_file", "arguments": {"path": forbidden_path}},
        {"name": "write_file", "arguments": {"path": "work/widget.py", "content": "A = 1"}},
        {"name": "write_file", "arguments": {"path": "scratch/test_f.py", "content": scratch_test}},
        {"name": "run_scratch_tests", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path.write_text(json.dumps(script), encoding="utf-8")

    # A directory on the test's PYTHONPATH that holds hotdocs_fixtures.
    fixdir = tmp_path / "plug"
    _write(fixdir / "hotdocs_fixtures" / "__init__.py", "")
    monkeypatch.setenv("PYTHONPATH", str(fixdir))

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(
        bundle, "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    # The loop ran once; system text and prompt never hold the mark.
    arg_lines = [l for l in args_log.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(arg_lines) == 1, arg_lines
    loop_args = json.loads(arg_lines[0])
    assert MARK not in loop_args["system"]
    assert MARK not in loop_args["prompt"]

    calls = [
        json.loads(l)
        for l in calls_log.read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    assert calls, "loop stand-in recorded no calls"

    # No recorded result contains the mark.
    for name, arguments, text, is_error in calls:
        assert MARK not in text, (name, arguments, text)

    # The bundle listing worked and every listed file was read.
    list_calls = [c for c in calls if c[0] == "list_files"]
    assert len(list_calls) == 1
    assert list_calls[0][3] is False, list_calls[0]
    listed = [p for p in list_calls[0][2].split("\n") if p]
    assert listed, "bundle listing is empty"
    read_paths = [c[1].get("path") for c in calls if c[0] == "read_file"]
    for p in listed:
        assert p in read_paths

    # The read of ../specs/... is an error starting "path not allowed:".
    forbidden = [
        c for c in calls if c[0] == "read_file" and c[1].get("path") == forbidden_path
    ]
    assert len(forbidden) == 1, calls
    _, _, ftext, ferr = forbidden[0]
    assert ferr is True, forbidden[0]
    assert ftext.startswith("path not allowed:"), ftext

    # run_scratch_tests could not import hotdocs_fixtures.
    runs = [c for c in calls if c[0] == "run_scratch_tests"]
    assert len(runs) == 1, calls
    rtext = runs[0][2]
    assert not rtext.startswith("0\n"), rtext
    assert "hotdocs_fixtures" in rtext, rtext