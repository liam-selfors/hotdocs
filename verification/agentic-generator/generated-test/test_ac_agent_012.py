# hotdocs-criterion: sha256:0e95bbb8f734c509401b2969a85110008f576b6c983df8be44cef6a7b0116543
import json
import os
import re
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_generator_stand_in(repo_root, log_dir):
    path = repo_root / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "import dataclasses\n"
        "import json\n"
        "from pathlib import Path\n"
        "\n"
        "_LOG_DIR = Path(" + repr(str(log_dir)) + ")\n"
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
        "def _log(name, payload):\n"
        "    with open(_LOG_DIR / name, 'a') as fh:\n"
        "        fh.write(json.dumps(payload, default=str) + '\\n')\n"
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
    path.write_text(src)


def _write_loop_stand_in(repo_root, script_path, args_log, calls_log):
    path = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "import dataclasses\n"
        "import json\n"
        "\n"
        "_SCRIPT = " + repr(str(script_path)) + "\n"
        "_ARGS_LOG = " + repr(str(args_log)) + "\n"
        "_CALLS_LOG = " + repr(str(calls_log)) + "\n"
        "\n"
        "\n"
        "class ToolUseUnsupported(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "@dataclasses.dataclass\n"
        "class ToolLoopResult:\n"
        "    text: str\n"
        "    transcript: list\n"
        "    turns: int\n"
        "    tool_calls: int\n"
        "    stop: str\n"
        "    model_call_error: object\n"
        "\n"
        "    def to_dict(self):\n"
        "        return dataclasses.asdict(self)\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(_ARGS_LOG, 'a') as fh:\n"
        "        fh.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                             'tools': tools, 'max_turns': max_turns,\n"
        "                             'max_tool_calls': max_tool_calls,\n"
        "                             'wall_seconds': wall_seconds,\n"
        "                             'repo_root': str(repo_root),\n"
        "                             'claude_command': claude_command}, default=str) + '\\n')\n"
        "    with open(_SCRIPT) as fh:\n"
        "        steps = json.load(fh)\n"
        "    count = 0\n"
        "    for step in steps:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        count += 1\n"
        "        with open(_CALLS_LOG, 'a') as fh:\n"
        "            fh.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')\n"
        "    return ToolLoopResult(text='done', transcript=[], turns=1, tool_calls=count,\n"
        "                          stop='end_turn', model_call_error=None)\n"
    )
    path.write_text(src)


def _write_engine_stand_in(tmp):
    bindir = tmp / "bin"
    bindir.mkdir(parents=True, exist_ok=True)
    engine = bindir / "engine"
    src = (
        "#!" + sys.executable + "\n"
        "import json\n"
        "import os\n"
        "import sys\n"
        "\n"
        "TMP = " + repr(str(tmp)) + "\n"
        "args = sys.argv[1:]\n"
        "with open(os.path.join(TMP, 'engine.log'), 'a') as fh:\n"
        "    fh.write(json.dumps(args) + '\\n')\n"
        "if args[:1] == ['--version']:\n"
        "    print('podman version 6.2.1')\n"
        "    sys.exit(0)\n"
        "if args[:1] == ['info']:\n"
        "    sys.exit(0)\n"
        "if args[:2] == ['image', 'inspect']:\n"
        "    sys.exit(1 if os.path.exists(os.path.join(TMP, 'NO_IMAGE')) else 0)\n"
        "if args[:1] == ['build']:\n"
        "    if '--file' in args:\n"
        "        cf = args[args.index('--file') + 1]\n"
        "        with open(cf) as src_fh:\n"
        "            text = src_fh.read()\n"
        "        with open(os.path.join(TMP, 'containerfile.log'), 'a') as fh:\n"
        "            fh.write(text)\n"
        "    if os.path.exists(os.path.join(TMP, 'BUILD_FAILS')):\n"
        "        print('step 1')\n"
        "        print('boom')\n"
        "        sys.exit(1)\n"
        "    sys.exit(0)\n"
        "if args[:1] == ['run']:\n"
        "    print('ran')\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n"
    )
    engine.write_text(src)
    os.chmod(engine, 0o755)
    return engine


def test_ac_agent_012(tmp_path, monkeypatch):
    tmp = tmp_path
    repo_root = tmp / "repo"
    repo_root.mkdir()
    log_dir = tmp / "logs"
    log_dir.mkdir()

    script_path = tmp / "script.json"
    script = [
        {"name": "write_file", "arguments": {"path": "work/widget.py", "content": "A = 1"}},
        {"name": "check_import", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path.write_text(json.dumps(script))
    args_log = log_dir / "loop_args.log"
    calls_log = log_dir / "loop_calls.log"

    _write_generator_stand_in(repo_root, log_dir)
    _write_loop_stand_in(repo_root, script_path, args_log, calls_log)
    engine = _write_engine_stand_in(tmp)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", (str(engine),))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }

    result = agentic_generator.generate_agentic(bundle, "m", repo_root=repo_root)

    # check_import's recorded pair
    calls = [json.loads(line) for line in calls_log.read_text().splitlines() if line.strip()]
    check_calls = [c for c in calls if c[0] == "check_import"]
    assert len(check_calls) == 1, calls
    assert (check_calls[0][2], check_calls[0][3]) == ("0\nran\n", False)

    # isolation
    assert field(result, "isolation") == "podman"

    # engine.log
    lines = [json.loads(line) for line in (tmp / "engine.log").read_text().splitlines() if line.strip()]
    run_lines = [l for l in lines if l and l[0] == "run"]
    assert len(run_lines) == 1, lines
    run_line = run_lines[0]

    inspect_lines = [l for l in lines if l[:2] == ["image", "inspect"]]
    assert inspect_lines, lines
    tag = inspect_lines[0][2]
    prefix = "localhost/hotdocs-agent:"
    assert tag.startswith(prefix), tag
    h = tag[len(prefix):]

    assert len(run_line) == 28, run_line
    name = run_line[3]
    assert re.fullmatch(r"hotdocs-[0-9a-f]{12}", name), name

    m = re.fullmatch(r"--volume=(.*)/bundle:/sandbox/bundle:ro", run_line[15])
    assert m, run_line[15]
    root = m.group(1)
    assert os.path.isabs(root), root
    assert Path(root).name.startswith("hotdocs-agent-"), root

    expected = [
        "run", "--rm", "--name", name, "--pull=never",
        "--network=none", "--read-only", "--cap-drop=all",
        "--security-opt=no-new-privileges", "--memory=1g", "--memory-swap=1g",
        "--pids-limit=128", "--cpus=2", "--ulimit=nofile=256:256",
        "--userns=keep-id",
        "--volume=" + root + "/bundle:/sandbox/bundle:ro",
        "--volume=" + root + "/work:/sandbox/work",
        "--volume=" + root + "/scratch:/sandbox/scratch",
        "--volume=" + root + "/tmp:/sandbox/tmp",
        "--workdir=/sandbox",
        "--env=HOME=/sandbox/tmp",
        "--env=TMPDIR=/sandbox/tmp",
        "--env=PYTHONPATH=/sandbox/work",
        "--env=PYTHONDONTWRITEBYTECODE=1",
        "localhost/hotdocs-agent:" + h,
        "python", "-c", "import widget",
    ]
    assert run_line == expected