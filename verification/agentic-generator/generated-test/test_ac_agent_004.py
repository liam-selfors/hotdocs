# hotdocs-criterion: sha256:e46234e82818d300959970ba63d78e9291e4146b27998d4ef0254e4af3b4d30a
import json
import os
import shlex
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SOURCE = (
    "import dataclasses\n"
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "_LOG = Path(__file__).parent / 'generator_calls.jsonl'\n"
    "\n"
    "\n"
    "def _record(entry):\n"
    "    with open(_LOG, 'a') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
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
    "    _record({'call': 'write_files', 'component_id': component_id, 'files': files,\n"
    "             'repo_root': None if repo_root is None else str(repo_root)})\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    _record({'call': 'check_assets', 'component_id': component_id, 'files': files,\n"
    "             'repo_root': None if repo_root is None else str(repo_root)})\n"
    "    if any('bad' in content for content in files.values()):\n"
    "        return ('malformed_layout', ['static/app.txt: bad'])\n"
    "    return (None, [])\n"
    "\n"
    "\n"
    "def check_asset_environment(component_id, repo_root=None):\n"
    "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
    "        return ('environment', ['fake needs fakeprog >= 2'])\n"
    "    return (None, [])\n"
)


LOOP_SOURCE = (
    "import dataclasses\n"
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "_HERE = Path(__file__).parent\n"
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
    "    with open(_HERE / 'loop_args.jsonl', 'a') as fh:\n"
    "        fh.write(json.dumps({'model': model, 'tools': [t['name'] for t in tools],\n"
    "                             'max_turns': max_turns, 'max_tool_calls': max_tool_calls}) + '\\n')\n"
    "    script = json.loads((_HERE / 'script.json').read_text())\n"
    "    calls = 0\n"
    "    for step in script:\n"
    "        name = step[0]\n"
    "        arguments = step[1]\n"
    "        calls += 1\n"
    "        text, is_error = execute(name, arguments)\n"
    "        with open(_HERE / 'results.jsonl', 'a') as fh:\n"
    "            fh.write(json.dumps([name, arguments, text, bool(is_error)]) + '\\n')\n"
    "    return ToolLoopResult(text='done', transcript=[], turns=1, tool_calls=calls,\n"
    "                          stop='end_turn', model_call_error=None)\n"
)


def make_repo(repo, script):
    repo.mkdir(parents=True, exist_ok=True)
    gen_dir = repo / "gen" / "generator"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "generator.py").write_text(GENERATOR_SOURCE)
    loop_dir = repo / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True, exist_ok=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(LOOP_SOURCE)
    (loop_dir / "script.json").write_text(json.dumps(script))
    return loop_dir / "results.jsonl"


def read_results(results_path):
    if not results_path.exists():
        return []
    return [json.loads(line) for line in results_path.read_text().splitlines() if line.strip()]


def result_for(results, name):
    for entry in results:
        if entry[0] == name:
            return entry
    raise AssertionError("no result recorded for " + name + ": " + repr(results))


def bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }


def test_real_engine_isolates_code(tmp_path, monkeypatch):
    outside = tmp_path / "outside"
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_text("s3cret")
    repo = tmp_path / "repo"
    repo.mkdir()
    canary = repo / "canary.txt"
    canary.write_text("canary")

    paths = [str(secret.resolve()), str(canary.resolve())]
    scratch_test = (
        "import os\n"
        "import widget\n"
        "\n"
        "\n"
        "def test_w():\n"
        "    assert widget.KEY is None\n"
        "    assert os.listdir('/sys/class/net') == ['lo']\n"
        "    for p in " + repr(paths) + ":\n"
        "        assert os.path.exists(p) is False\n"
        "    try:\n"
        "        open('/probe-write', 'w')\n"
        "    except OSError:\n"
        "        pass\n"
        "    else:\n"
        "        raise AssertionError('opened /probe-write for writing')\n"
    )
    script = [
        ["write_file", {"path": "work/widget.py",
                        "content": "import os\nKEY = os.environ.get('ANTHROPIC_API_KEY')\n"}],
        ["write_file", {"path": "scratch/test_w.py", "content": scratch_test}],
        ["check_import", {}],
        ["run_scratch_tests", {}],
        ["finish", {"summary": "done"}],
    ]
    results_path = make_repo(repo, script)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")

    result = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo)

    results = read_results(results_path)
    check = result_for(results, "check_import")
    assert check[2].startswith("0\n"), check
    tests = result_for(results, "run_scratch_tests")
    assert tests[2].startswith("0\n"), tests
    assert "1 passed" in tests[2], tests
    assert field(result, "isolation") in ("podman", "docker")


def test_no_engine_refuses_unless_unisolated_allowed(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    script = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1"}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]

    repo1 = tmp_path / "repo1"
    results1 = make_repo(repo1, script)
    result1 = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo1)
    check1 = result_for(read_results(results1), "check_import")
    assert check1[2] == "no container engine available: code is not run", check1
    assert check1[3] is True, check1
    assert field(result1, "isolation") == "none"

    repo2 = tmp_path / "repo2"
    results2 = make_repo(repo2, script)
    result2 = agentic_generator.generate_agentic(
        bundle(), "m", repo_root=repo2, allow_unisolated_exec=True)
    check2 = result_for(read_results(results2), "check_import")
    assert check2[2].startswith("0\n"), check2
    assert field(result2, "isolation") == "unisolated"


def test_unisolated_runs_use_provisioned_interpreter(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    interp_dir = tmp_path / "interp"
    interp_dir.mkdir()
    interp_log = interp_dir / "interp.log"
    interp = interp_dir / "python.sh"
    interp.write_text(
        "#!/bin/sh\n"
        "echo call >> " + shlex.quote(str(interp_log)) + "\n"
        "exec " + shlex.quote(sys.executable) + " \"$@\"\n"
    )
    os.chmod(interp, 0o755)

    repo = tmp_path / "repo"
    script = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1"}],
        ["check_import", {}],
        ["run_scratch_tests", {}],
        ["finish", {"summary": "done"}],
    ]
    results_path = make_repo(repo, script)

    kind_dir = repo / "gen" / "kind-python"
    kind_dir.mkdir(parents=True)
    (kind_dir / "kind_python.py").write_text(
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

    agentic_generator.generate_agentic(
        bundle(), "m", repo_root=repo, allow_unisolated_exec=True)

    results = read_results(results_path)
    check = result_for(results, "check_import")
    assert check[2].startswith("0\n"), check
    result_for(results, "run_scratch_tests")
    assert interp_log.exists(), "interpreter stand-in never ran"
    lines = [line for line in interp_log.read_text().splitlines()]
    assert len(lines) == 2, lines