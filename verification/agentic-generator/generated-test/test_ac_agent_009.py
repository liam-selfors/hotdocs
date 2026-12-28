# hotdocs-criterion: sha256:cc03975bb83103500472e9fc16112a9bdce6a990f308427ff07208c57aa4fcf6
import json
import os
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_generator_stand_in(repo_root):
    base = repo_root / "gen" / "generator"
    base.mkdir(parents=True, exist_ok=True)
    log_dir = repo_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    write_log = str(log_dir / "write_files.log")
    assets_log = str(log_dir / "check_assets.log")
    no_env = str(repo_root / "NO_ENV")
    src = (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "\n"
        "WRITE_LOG = " + repr(write_log) + "\n"
        "ASSETS_LOG = " + repr(assets_log) + "\n"
        "NO_ENV = " + repr(no_env) + "\n"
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
        "    with open(WRITE_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "    for content in files.values():\n"
        "        if 'bad' in content:\n"
        "            return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if os.path.exists(NO_ENV):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    (base / "generator.py").write_text(src)


def write_loop_stand_in(repo_root, steps):
    base = repo_root / "gen" / "llm-tool-endpoint"
    base.mkdir(parents=True, exist_ok=True)
    log_dir = repo_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    script_path = log_dir / "script.json"
    script_path.write_text(json.dumps(steps))
    calls_log = log_dir / "calls.log"
    args_log = log_dir / "loop_args.log"
    src = (
        "import json\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "CALLS_LOG = " + repr(str(calls_log)) + "\n"
        "ARGS_LOG = " + repr(str(args_log)) + "\n"
        "\n"
        "class _Result:\n"
        "    def __init__(self, n):\n"
        "        self.text = 'done'\n"
        "        self.transcript = []\n"
        "        self.turns = 1\n"
        "        self.tool_calls = n\n"
        "        self.stop = 'end_turn'\n"
        "        self.model_call_error = None\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    names = [t['name'] if isinstance(t, dict) else getattr(t, 'name', None) for t in tools]\n"
        "    with open(ARGS_LOG, 'a') as f:\n"
        "        f.write(json.dumps({'model': model, 'tools': names,\n"
        "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
        "                            'repo_root': str(repo_root)}) + '\\n')\n"
        "    with open(SCRIPT) as f:\n"
        "        steps = json.load(f)\n"
        "    n = 0\n"
        "    for name, arguments in steps:\n"
        "        text, is_error = execute(name, arguments)\n"
        "        n += 1\n"
        "        with open(CALLS_LOG, 'a') as f:\n"
        "            f.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
        "    return _Result(n)\n"
    )
    (base / "llm_tool_endpoint.py").write_text(src)
    return calls_log


def read_calls(calls_log):
    lines = [l for l in calls_log.read_text().splitlines() if l.strip()]
    return [json.loads(l) for l in lines]


def bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def test_tools_follow_paths_limits_and_cut(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    steps = [
        ["write_file", {"path": "work/pkg/a.py", "content": "A = 1"}],
        ["write_file", {"path": "work/pkg/b.py", "content": "B = 2"}],
        ["list_files", {"path": "work"}],
        ["read_file", {"path": "work/pkg"}],
        ["write_file", {"path": "scratch/long.txt", "content": "y" * 9000}],
        ["read_file", {"path": "scratch/long.txt"}],
    ]
    for i in range(1, 198):
        steps.append(["write_file", {"path": "scratch/f" + str(i).zfill(3) + ".py", "content": "x = 0"}])
    steps += [
        ["write_file", {"path": "scratch/f198.py", "content": "x = 0"}],
        ["write_file", {"path": "work/pkg/a.py", "content": "A = 2"}],
        ["read_file", {"path": "work/pkg/a.py"}],
        ["delete_file", {"path": "work/pkg/b.py"}],
        ["write_file", {"path": "scratch/f198.py", "content": "x = 0"}],
        ["finish", {"summary": "done"}],
    ]

    write_generator_stand_in(repo_root)
    calls_log = write_loop_stand_in(repo_root, steps)

    agentic_generator.generate_agentic(bundle(), "m", repo_root=repo_root)

    expected = [
        ("wrote work/pkg/a.py", False),
        ("wrote work/pkg/b.py", False),
        ("work/pkg/a.py\nwork/pkg/b.py", False),
        ("not found: work/pkg", True),
        ("wrote scratch/long.txt", False),
        ("y" * 8192 + "\n[truncated]", False),
    ]
    for i in range(1, 198):
        expected.append(("wrote scratch/f" + str(i).zfill(3) + ".py", False))
    expected += [
        ("too many files: limit 200", True),
        ("wrote work/pkg/a.py", False),
        ("A = 2", False),
        ("deleted work/pkg/b.py", False),
        ("wrote scratch/f198.py", False),
        ("finished", False),
    ]

    calls = read_calls(calls_log)
    got = [(c[2], c[3]) for c in calls]
    assert len(got) == len(expected), (len(got), len(expected))
    for index, (g, e) in enumerate(zip(got, expected)):
        assert g[0] == e[0], (index, steps[index][0], g[0][:200], e[0][:200])
        assert isinstance(g[1], bool) and g[1] == e[1], (index, g, e)


def test_check_import_unisolated(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    steps = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1"}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    write_generator_stand_in(repo_root)
    calls_log = write_loop_stand_in(repo_root, steps)

    result = agentic_generator.generate_agentic(
        bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    calls = read_calls(calls_log)
    check = [c for c in calls if c[0] == "check_import"]
    assert len(check) == 1, calls
    assert check[0][2] == "0\n", check[0]
    assert check[0][3] is False, check[0]
    assert field(result, "isolation") == "unisolated"