# hotdocs-criterion: sha256:628849ec40d81ed7815be959ac8d59a4c9fffe5fe6b0ab52b313261887e88969
import json
import os
import re
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_generator_stand_in(repo, logs):
    path = repo / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "import json",
        "from dataclasses import dataclass, field",
        "from pathlib import Path",
        "",
        "LOGS = " + repr(str(logs)),
        "",
        "",
        "@dataclass",
        "class GenerationResult:",
        "    component_id: str = ''",
        "    spec_bundle_hash: str = ''",
        "    model: str = ''",
        "    prompt_version: str = ''",
        "    cache_hit: bool = False",
        "    files: dict = field(default_factory=dict)",
        "    model_call_error: object = None",
        "    refused: object = None",
        "    retry_feedback: object = None",
        "    mode: str = 'single'",
        "    transcript_sha256: object = None",
        "    turns: int = 1",
        "    tool_calls: int = 0",
        "    isolation: object = None",
        "",
        "",
        "def _log(name, payload):",
        "    with open(Path(LOGS) / name, 'a') as f:",
        "        f.write(json.dumps(payload, default=str) + '\\n')",
        "",
        "",
        "def check_write_allowed(bundle, repo_root=None):",
        "    return None",
        "",
        "",
        "def render_prompt_sections(bundle, retry_feedback=None):",
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]",
        "",
        "",
        "def write_files(component_id, files, repo_root=None):",
        "    _log('write_files.log', [component_id, files, str(repo_root)])",
        "",
        "",
        "def check_assets(component_id, files, repo_root=None):",
        "    _log('check_assets.log', [component_id, files, str(repo_root)])",
        "    for content in files.values():",
        "        if 'bad' in content:",
        "            return ('malformed_layout', ['static/app.txt: bad'])",
        "    return (None, [])",
        "",
        "",
        "def check_asset_environment(component_id, repo_root=None):",
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():",
        "        return ('environment', ['fake needs fakeprog >= 2'])",
        "    return (None, [])",
        "",
    ]
    path.write_text("\n".join(lines))


def _write_loop_stand_in(repo, logs, script_path):
    path = repo / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "import json",
        "from dataclasses import dataclass, field, asdict",
        "from pathlib import Path",
        "",
        "LOGS = " + repr(str(logs)),
        "SCRIPT = " + repr(str(script_path)),
        "",
        "",
        "class ToolUseUnsupported(Exception):",
        "    pass",
        "",
        "",
        "@dataclass",
        "class ToolLoopResult:",
        "    text: str = ''",
        "    transcript: list = field(default_factory=list)",
        "    turns: int = 0",
        "    tool_calls: int = 0",
        "    stop: str = 'end_turn'",
        "    model_call_error: object = None",
        "",
        "    def to_dict(self):",
        "        return asdict(self)",
        "",
        "",
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,",
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,",
        "                  claude_command='claude'):",
        "    with open(Path(LOGS) / 'loop_args.log', 'a') as f:",
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,",
        "                            'tools': tools, 'max_turns': max_turns,",
        "                            'max_tool_calls': max_tool_calls,",
        "                            'wall_seconds': wall_seconds,",
        "                            'repo_root': str(repo_root),",
        "                            'claude_command': claude_command}, default=str) + '\\n')",
        "    with open(SCRIPT) as f:",
        "        steps = json.load(f)",
        "    calls = 0",
        "    for name, arguments in steps:",
        "        calls += 1",
        "        text, is_error = execute(name, arguments)",
        "        with open(Path(LOGS) / 'loop_calls.log', 'a') as f:",
        "            f.write(json.dumps([name, arguments, text, is_error]) + '\\n')",
        "    return ToolLoopResult(text='done', transcript=[], turns=1, tool_calls=calls,",
        "                          stop='end_turn', model_call_error=None)",
        "",
    ]
    path.write_text("\n".join(lines))


def _write_engine_stand_in(tmp):
    bindir = tmp / "bin"
    bindir.mkdir(parents=True, exist_ok=True)
    engine = bindir / "engine"
    lines = [
        "#!" + sys.executable,
        "import json",
        "import os",
        "import sys",
        "",
        "BASE = " + repr(str(tmp)),
        "args = sys.argv[1:]",
        "with open(os.path.join(BASE, 'engine.log'), 'a') as f:",
        "    f.write(json.dumps(args) + '\\n')",
        "if args[:1] == ['--version']:",
        "    print('podman version 6.2.1')",
        "    sys.exit(0)",
        "if args[:1] == ['info']:",
        "    sys.exit(0)",
        "if args[:2] == ['image', 'inspect']:",
        "    sys.exit(1 if os.path.exists(os.path.join(BASE, 'NO_IMAGE')) else 0)",
        "if args[:1] == ['build']:",
        "    i = args.index('--file')",
        "    with open(args[i + 1]) as src:",
        "        text = src.read()",
        "    with open(os.path.join(BASE, 'containerfile.log'), 'a') as f:",
        "        f.write(text)",
        "    if os.path.exists(os.path.join(BASE, 'BUILD_FAILS')):",
        "        print('step 1')",
        "        print('boom')",
        "        sys.exit(1)",
        "    sys.exit(0)",
        "if args[:1] == ['run']:",
        "    print('ran')",
        "    sys.exit(0)",
        "sys.exit(0)",
        "",
    ]
    engine.write_text("\n".join(lines))
    os.chmod(engine, 0o755)
    return engine


def test_ac_agent_012(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()

    script_path = tmp_path / "script.json"
    script_path.write_text(json.dumps([
        ["write_file", {"path": "work/widget.py", "content": "A = 1\n"}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]))

    _write_generator_stand_in(repo, logs)
    _write_loop_stand_in(repo, logs, script_path)
    engine = _write_engine_stand_in(tmp_path)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", (str(engine),))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    result = agentic_generator.generate_agentic(bundle, "m", repo_root=repo)

    # check_import's recorded pair
    call_lines = (logs / "loop_calls.log").read_text().splitlines()
    calls = [json.loads(line) for line in call_lines if line.strip()]
    check_calls = [c for c in calls if c[0] == "check_import"]
    assert len(check_calls) == 1, calls
    assert check_calls[0][2] == "0\nran\n"
    assert check_calls[0][3] is False

    # isolation
    assert field(result, "isolation") == "podman"

    # engine log
    engine_lines = [
        json.loads(line)
        for line in (tmp_path / "engine.log").read_text().splitlines()
        if line.strip()
    ]
    inspect_lines = [l for l in engine_lines if l[:2] == ["image", "inspect"]]
    assert inspect_lines, engine_lines
    tag = inspect_lines[0][2]
    assert tag.startswith("localhost/hotdocs-agent:")

    run_lines = [l for l in engine_lines if l and l[0] == "run"]
    assert len(run_lines) == 1, engine_lines
    run = run_lines[0]

    assert len(run) == 28, run
    assert re.fullmatch(r"hotdocs-[0-9a-f]{12}", run[3]), run[3]

    m = re.fullmatch(r"--volume=(.+)/bundle:/sandbox/bundle:ro", run[15])
    assert m, run[15]
    root = m.group(1)
    assert os.path.isabs(root)
    assert Path(root).name.startswith("hotdocs-agent-")

    expected = [
        "run", "--rm", "--name", run[3], "--pull=never",
        "--network=none",
        "--read-only",
        "--cap-drop=all",
        "--security-opt=no-new-privileges",
        "--memory=1g",
        "--memory-swap=1g",
        "--pids-limit=128",
        "--cpus=2",
        "--ulimit=nofile=256:256",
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
        tag,
        "python", "-c", "import widget",
    ]
    assert run == expected