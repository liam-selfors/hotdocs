# hotdocs-criterion: sha256:4a9fadcde7a17ba35160de1eb09eca031d607fc01990b59971da23668c312ac2
import json
import os
import shlex
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SRC_BODY = (
    "import json\n"
    "import os\n"
    "from dataclasses import dataclass, field\n"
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
    "def _log(entry):\n"
    "    with open(GEN_LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry) + '\\n')\n"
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
    "    _log(['write_files', component_id, files, str(repo_root)])\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _log(['check_assets', component_id, files, str(repo_root)])\n"
    "    if any('bad' in c for c in files.values()):\n"
    "        return ('malformed_layout', ['static/app.txt: bad'])\n"
    "    return (None, [])\n"
    "\n"
    "\n"
    "def check_asset_environment(component_id, repo_root=None):\n"
    "    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), 'NO_ENV')):\n"
    "        return ('environment', ['fake needs fakeprog >= 2'])\n"
    "    return (None, [])\n"
)


LOOP_SRC_BODY = (
    "import json\n"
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
    "    with open(ARGS_LOG, 'a') as f:\n"
    "        f.write(json.dumps({'model': model, 'tools': [t['name'] for t in tools],\n"
    "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
    "                            'wall_seconds': wall_seconds,\n"
    "                            'claude_command': claude_command}) + '\\n')\n"
    "    with open(SCRIPT) as f:\n"
    "        steps = json.load(f)\n"
    "    calls = 0\n"
    "    for step in steps:\n"
    "        text, is_error = execute(step['name'], step['arguments'])\n"
    "        calls += 1\n"
    "        with open(CALL_LOG, 'a') as f:\n"
    "            f.write(json.dumps([step['name'], step['arguments'], text, bool(is_error)]) + '\\n')\n"
    "    return ToolLoopResult('done', [{'role': 'user', 'content': prompt}], 1, calls, 'end_turn', None)\n"
)


def make_repo(repo_root, script):
    repo_root = Path(repo_root)
    repo_root.mkdir(parents=True, exist_ok=True)
    logs = repo_root.parent / (repo_root.name + "-logs")
    logs.mkdir(parents=True, exist_ok=True)
    script_path = logs / "script.json"
    script_path.write_text(json.dumps(script))
    call_log = logs / "calls.jsonl"
    args_log = logs / "loop_args.jsonl"
    gen_log = logs / "generator.jsonl"

    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "generator.py").write_text(
        "GEN_LOG = " + repr(str(gen_log)) + "\n" + GENERATOR_SRC_BODY
    )

    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True, exist_ok=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        "SCRIPT = " + repr(str(script_path)) + "\n"
        + "CALL_LOG = " + repr(str(call_log)) + "\n"
        + "ARGS_LOG = " + repr(str(args_log)) + "\n"
        + LOOP_SRC_BODY
    )
    return call_log


def read_calls(call_log):
    if not Path(call_log).exists():
        return []
    return [json.loads(line) for line in Path(call_log).read_text().splitlines() if line.strip()]


def result_of(calls, name):
    found = [c for c in calls if c[0] == name]
    assert found, "no call to " + name + " recorded: " + repr(calls)
    return found[0][2], found[0][3]


def bundle():
    return {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64, "hint_code": None}


def test_real_engine_isolates_code(tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_text("s3cret")
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    canary = repo_root / "canary.txt"
    canary.write_text("canary")

    paths = [str(secret), str(canary), os.path.realpath(str(secret)), os.path.realpath(str(canary))]
    test_src = (
        "import os\n"
        "import widget\n"
        "\n"
        "\n"
        "def test_w():\n"
        "    assert widget.KEY is None\n"
        "    assert os.listdir('/sys/class/net') == ['lo']\n"
        "    for p in " + repr(paths) + ":\n"
        "        assert os.path.exists(p) is False\n"
        "    raised = False\n"
        "    try:\n"
        "        open('/probe-write', 'w')\n"
        "    except OSError:\n"
        "        raised = True\n"
        "    assert raised\n"
    )
    script = [
        {"name": "write_file", "arguments": {
            "path": "work/widget.py",
            "content": "import os\nKEY = os.environ.get('ANTHROPIC_API_KEY')\n"}},
        {"name": "write_file", "arguments": {"path": "scratch/test_w.py", "content": test_src}},
        {"name": "check_import", "arguments": {}},
        {"name": "run_scratch_tests", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    call_log = make_repo(repo_root, script)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")

    result = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo_root)

    calls = read_calls(call_log)
    ci_text, _ = result_of(calls, "check_import")
    rs_text, _ = result_of(calls, "run_scratch_tests")
    assert ci_text.startswith("0\n"), ci_text
    assert rs_text.startswith("0\n"), rs_text
    assert "1 passed" in rs_text, rs_text
    assert field(result, "isolation") in ("podman", "docker")


def _simple_script(with_tests=False):
    script = [
        {"name": "write_file", "arguments": {"path": "work/widget.py", "content": "A = 1"}},
        {"name": "check_import", "arguments": {}},
    ]
    if with_tests:
        script.append({"name": "run_scratch_tests", "arguments": {}})
    script.append({"name": "finish", "arguments": {"summary": "done"}})
    return script


def test_no_engine_refuses_unless_unisolated_allowed(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    repo_a = tmp_path / "repo_a"
    log_a = make_repo(repo_a, _simple_script())
    result_a = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo_a)
    text_a, err_a = result_of(read_calls(log_a), "check_import")
    assert text_a == "no container engine available: code is not run"
    assert err_a is True
    assert field(result_a, "isolation") == "none"

    repo_b = tmp_path / "repo_b"
    log_b = make_repo(repo_b, _simple_script())
    result_b = agentic_generator.generate_agentic(
        bundle(), "m", repo_root=repo_b, allow_unisolated_exec=True
    )
    text_b, _ = result_of(read_calls(log_b), "check_import")
    assert text_b.startswith("0\n"), text_b
    assert field(result_b, "isolation") == "unisolated"


def test_unisolated_uses_provisioned_interpreter(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    repo_root = tmp_path / "repo"
    call_log = make_repo(repo_root, _simple_script(with_tests=True))

    interp_dir = tmp_path / "interp"
    interp_dir.mkdir()
    interp_log = interp_dir / "interp.log"
    interp = interp_dir / "python.sh"
    interp.write_text(
        "#!/bin/sh\n"
        + "echo run >> " + shlex.quote(str(interp_log)) + "\n"
        + "exec " + shlex.quote(sys.executable) + ' "$@"\n'
    )
    interp.chmod(0o755)

    kind_dir = repo_root / "gen" / "kind-python"
    kind_dir.mkdir(parents=True, exist_ok=True)
    (kind_dir / "kind_python.py").write_text(
        "KIND = 'python'\n"
        "INTERPRETER = " + repr(str(interp)) + "\n"
        "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {'names': []}\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {'ok': True, 'reason': '', 'versions': {}, 'lockfile_sha256': None,\n"
        "            'interpreter': INTERPRETER}\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )

    result = agentic_generator.generate_agentic(
        bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    text, _ = result_of(read_calls(call_log), "check_import")
    assert text.startswith("0\n"), text
    assert interp_log.exists()
    lines = [l for l in interp_log.read_text().splitlines() if l.strip()]
    assert len(lines) == 2, lines
    assert field(result, "isolation") == "unisolated"