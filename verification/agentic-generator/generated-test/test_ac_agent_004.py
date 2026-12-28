# hotdocs-criterion: sha256:e5bf09fdc80c4c25d2ea7994d4d5a8760d60520cb4a446c04cc75b4cb26917be
import json
import os
import shlex
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_STANDIN = (
    "import json\n"
    "from dataclasses import dataclass, field\n"
    "from pathlib import Path\n"
    "\n"
    "HERE = Path(__file__).resolve().parent\n"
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
    "    with open(HERE / 'write_files.jsonl', 'a') as f:\n"
    "        f.write(json.dumps({'component_id': component_id, 'files': files,\n"
    "                            'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    with open(HERE / 'check_assets.jsonl', 'a') as f:\n"
    "        f.write(json.dumps({'component_id': component_id, 'files': files,\n"
    "                            'repo_root': None if repo_root is None else str(repo_root)}) + '\\n')\n"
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


LOOP_STANDIN = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "HERE = Path(__file__).resolve().parent\n"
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
    "    with open(HERE / 'loop_args.jsonl', 'a') as f:\n"
    "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
    "                            'tools': [t.get('name') for t in tools],\n"
    "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
    "                            'wall_seconds': wall_seconds,\n"
    "                            'repo_root': None if repo_root is None else str(repo_root),\n"
    "                            'claude_command': claude_command}) + '\\n')\n"
    "    script = json.loads((HERE / 'script.json').read_text())\n"
    "    count = 0\n"
    "    for step in script:\n"
    "        name = step['name']\n"
    "        arguments = step['arguments']\n"
    "        text, is_error = execute(name, arguments)\n"
    "        count += 1\n"
    "        with open(HERE / 'calls.jsonl', 'a') as f:\n"
    "            f.write(json.dumps([name, arguments, text, bool(is_error)]) + '\\n')\n"
    "    return ToolLoopResult('done', [{'role': 'user', 'content': prompt}], 1, count,\n"
    "                          'end_turn', None)\n"
)


def make_repo(repo, script):
    repo.mkdir(parents=True, exist_ok=True)
    gen_dir = repo / "gen" / "generator"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "generator.py").write_text(GENERATOR_STANDIN)
    loop_dir = repo / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True, exist_ok=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(LOOP_STANDIN)
    (loop_dir / "script.json").write_text(json.dumps(script))
    calls = loop_dir / "calls.jsonl"
    if calls.exists():
        calls.unlink()
    return calls


def read_calls(calls_path):
    if not calls_path.exists():
        return []
    return [json.loads(line) for line in calls_path.read_text().splitlines() if line.strip()]


def call_result(calls, name):
    found = [c for c in calls if c[0] == name]
    assert found, "no recorded call of " + name + ": " + repr(calls)
    return found[-1]


def bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def step(name, **arguments):
    return {"name": name, "arguments": arguments}


def test_real_engine_runs_code_isolated(tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_text("s3cret")
    repo = tmp_path / "repo"
    repo.mkdir()
    canary = repo / "canary.txt"
    canary.write_text("canary")

    scratch = (
        "import os\n"
        "import pytest\n"
        "import widget\n"
        "\n"
        "\n"
        "def test_w():\n"
        "    assert widget.KEY is None\n"
        "    assert os.listdir(\"/sys/class/net\") == [\"lo\"]\n"
        "    for p in [" + repr(str(secret)) + ", " + repr(str(canary)) + "]:\n"
        "        assert os.path.exists(p) is False\n"
        "    with pytest.raises(OSError):\n"
        "        open(\"/probe-write\", \"w\")\n"
    )
    script = [
        step("write_file", path="work/widget.py",
             content="import os\nKEY = os.environ.get('ANTHROPIC_API_KEY')\n"),
        step("write_file", path="scratch/test_w.py", content=scratch),
        step("check_import"),
        step("run_scratch_tests"),
        step("finish", summary="done"),
    ]
    calls_path = make_repo(repo, script)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")

    result = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo)

    calls = read_calls(calls_path)
    imp = call_result(calls, "check_import")
    assert imp[2].startswith("0\n"), repr(imp) + " result: " + repr(result)
    tests = call_result(calls, "run_scratch_tests")
    assert tests[2].startswith("0\n"), repr(tests)
    assert "1 passed" in tests[2], repr(tests)
    assert field(result, "isolation") in ("podman", "docker")


def test_no_engine_refuses_unless_unisolated_allowed(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    script = [
        step("write_file", path="work/widget.py", content="A = 1"),
        step("check_import"),
        step("finish", summary="done"),
    ]

    repo1 = tmp_path / "repo1"
    calls1 = make_repo(repo1, script)
    result = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo1)
    imp = call_result(read_calls(calls1), "check_import")
    assert imp[2] == "no container engine available: code is not run", repr(imp)
    assert imp[3] is True
    assert field(result, "isolation") == "none"

    repo2 = tmp_path / "repo2"
    calls2 = make_repo(repo2, script)
    result2 = agentic_generator.generate_agentic(
        bundle(), "m", repo_root=repo2, allow_unisolated_exec=True)
    imp2 = call_result(read_calls(calls2), "check_import")
    assert imp2[2].startswith("0\n"), repr(imp2)
    assert field(result2, "isolation") == "unisolated"


def test_unisolated_runs_use_provisioned_interpreter(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    interp_dir = tmp_path / "interp"
    interp_dir.mkdir()
    interp_log = interp_dir / "interp.log"
    interp = interp_dir / "python.sh"
    interp.write_text(
        "#!/bin/sh\n"
        "printf '%s\\n' \"$*\" >> " + shlex.quote(str(interp_log)) + "\n"
        "exec " + shlex.quote(sys.executable) + " \"$@\"\n"
    )
    os.chmod(interp, 0o755)

    script = [
        step("write_file", path="work/widget.py", content="A = 1"),
        step("check_import"),
        step("run_scratch_tests"),
        step("finish", summary="done"),
    ]
    repo = tmp_path / "repo"
    calls_path = make_repo(repo, script)

    kind_dir = repo / "gen" / "kind-python"
    kind_dir.mkdir(parents=True)
    adapter = (
        "from pathlib import Path\n"
        "\n"
        "KIND = 'python'\n"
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
        "            'interpreter': " + repr(str(interp)) + "}\n"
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
    (kind_dir / "kind_python.py").write_text(adapter)

    agentic_generator.generate_agentic(
        bundle(), "m", repo_root=repo, allow_unisolated_exec=True)

    calls = read_calls(calls_path)
    imp = call_result(calls, "check_import")
    assert imp[2].startswith("0\n"), repr(imp)
    assert interp_log.exists(), "the provisioned interpreter was never run"
    lines = [l for l in interp_log.read_text().splitlines()]
    assert len(lines) == 2, repr(lines)
    assert "import widget" in lines[0], repr(lines)
    assert "pytest" in lines[1], repr(lines)