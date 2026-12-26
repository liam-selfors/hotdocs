# hotdocs-criterion: sha256:04d834e90cdb725da2c7837ee2cb53ed99caede327132bfeeb8bd40890c2f28a
import json
import os
import shlex
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SRC_TEMPLATE_HEAD = (
    "import json\n"
    "import os\n"
    "from dataclasses import dataclass, field\n"
    "\n"
)

GENERATOR_SRC_BODY = (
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
    "def _log(name, payload):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'call': name, 'args': payload}, default=str) + '\\n')\n"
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
    "    _log('write_files', [component_id, files, str(repo_root)])\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _log('check_assets', [component_id, files, str(repo_root)])\n"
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

LOOP_SRC_BODY = (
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
    "    with open(CALLS, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
    "                            'tools': tools, 'max_turns': max_turns,\n"
    "                            'max_tool_calls': max_tool_calls,\n"
    "                            'wall_seconds': wall_seconds,\n"
    "                            'repo_root': str(repo_root),\n"
    "                            'claude_command': claude_command}, default=str) + '\\n')\n"
    "    with open(SCRIPT, encoding='utf-8') as f:\n"
    "        script = json.load(f)\n"
    "    n = 0\n"
    "    for step in script:\n"
    "        name, arguments = step[0], step[1]\n"
    "        text, is_error = execute(name, arguments)\n"
    "        n += 1\n"
    "        with open(RESULTS, 'a', encoding='utf-8') as f:\n"
    "            f.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
    "    return ToolLoopResult('done', [], 1, n, 'end_turn', None)\n"
)


def make_repo(tmp_path, script):
    repo = tmp_path / "repo"
    (repo / "gen" / "generator").mkdir(parents=True)
    (repo / "gen" / "llm-tool-endpoint").mkdir(parents=True)
    logs = tmp_path / "logs"
    logs.mkdir()
    gen_log = logs / "generator.log"
    script_path = logs / "script.json"
    calls_path = logs / "loop_calls.log"
    results_path = logs / "results.log"
    script_path.write_text(json.dumps(script), encoding="utf-8")

    gen_src = GENERATOR_SRC_TEMPLATE_HEAD + "LOG = " + repr(str(gen_log)) + "\n" + GENERATOR_SRC_BODY
    (repo / "gen" / "generator" / "generator.py").write_text(gen_src, encoding="utf-8")

    loop_src = (
        "import json\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "CALLS = " + repr(str(calls_path)) + "\n"
        "RESULTS = " + repr(str(results_path)) + "\n"
        + LOOP_SRC_BODY
    )
    (repo / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py").write_text(loop_src, encoding="utf-8")
    return repo, results_path


def read_results(results_path):
    if not results_path.exists():
        return []
    out = []
    for line in results_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def result_of(results, name):
    found = [r for r in results if r[0] == name]
    assert found, "no result recorded for " + name + ": " + repr(results)
    return found[0]


def bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def test_real_engine_runs_code_in_a_container(tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_text("s3cret", encoding="utf-8")

    test_src = (
        "import os\n"
        "import pytest\n"
        "import widget\n"
        "\n"
        "\n"
        "def test_w():\n"
        "    assert widget.KEY is None\n"
        "    assert os.listdir('/sys/class/net') == ['lo']\n"
        "    for p in [" + repr(str(secret)) + ", " + repr(str(tmp_path / "repo" / "canary.txt")) + "]:\n"
        "        assert os.path.exists(p) is False\n"
        "    with pytest.raises(OSError):\n"
        "        open('/probe-write', 'w')\n"
    )
    script = [
        ["write_file", {"path": "work/widget.py",
                        "content": "import os\nKEY = os.environ.get('ANTHROPIC_API_KEY')\n"}],
        ["write_file", {"path": "scratch/test_w.py", "content": test_src}],
        ["check_import", {}],
        ["run_scratch_tests", {}],
        ["finish", {"summary": "done"}],
    ]
    repo, results_path = make_repo(tmp_path, script)
    canary = repo / "canary.txt"
    canary.write_text("canary", encoding="utf-8")
    assert os.path.exists(str(secret)) and os.path.exists(str(canary))

    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")

    result = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo)

    results = read_results(results_path)
    ci = result_of(results, "check_import")
    assert ci[2].startswith("0\n"), ci
    rst = result_of(results, "run_scratch_tests")
    assert rst[2].startswith("0\n"), rst
    assert "1 passed" in rst[2], rst
    assert field(result, "isolation") in ("podman", "docker")


def test_no_engine_refuses_unless_unisolated_allowed(tmp_path, monkeypatch):
    script = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1"}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    repo, results_path = make_repo(tmp_path, script)
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    result = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo)
    results = read_results(results_path)
    ci = result_of(results, "check_import")
    assert ci[2] == "no container engine available: code is not run"
    assert ci[3] is True
    assert field(result, "isolation") == "none"

    results_path.unlink()
    result = agentic_generator.generate_agentic(
        bundle(), "m", repo_root=repo, allow_unisolated_exec=True)
    results = read_results(results_path)
    ci = result_of(results, "check_import")
    assert ci[2].startswith("0\n"), ci
    assert field(result, "isolation") == "unisolated"


def test_unisolated_runs_use_provisioned_interpreter(tmp_path, monkeypatch):
    script = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1"}],
        ["check_import", {}],
        ["run_scratch_tests", {}],
        ["finish", {"summary": "done"}],
    ]
    repo, results_path = make_repo(tmp_path, script)

    interp_dir = tmp_path / "interp"
    interp_dir.mkdir()
    interp_log = interp_dir / "interpreter.log"
    interp = interp_dir / "python.sh"
    interp.write_text(
        "#!/bin/sh\n"
        "printf '%s\\n' \"$*\" >> " + shlex.quote(str(interp_log)) + "\n"
        "exec " + shlex.quote(sys.executable) + " \"$@\"\n",
        encoding="utf-8",
    )
    os.chmod(str(interp), 0o755)

    (repo / "gen" / "kind-python").mkdir(parents=True)
    adapter_src = (
        "INTERP = " + repr(str(interp)) + "\n"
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
        "            'interpreter': INTERP}\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {'generator': '', 'test_author': ''}\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        raise KeyError(entry)\n"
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
    (repo / "gen" / "kind-python" / "kind_python.py").write_text(adapter_src, encoding="utf-8")

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    agentic_generator.generate_agentic(
        bundle(), "m", repo_root=repo, allow_unisolated_exec=True)

    results = read_results(results_path)
    ci = result_of(results, "check_import")
    assert ci[2].startswith("0\n"), ci
    assert interp_log.exists()
    lines = [l for l in interp_log.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2, lines