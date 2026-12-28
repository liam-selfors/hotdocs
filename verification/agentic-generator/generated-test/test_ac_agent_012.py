# hotdocs-criterion: sha256:e47ffc228e601693e237f97bcfd20944e78995f6ce62d138a3fb1b0bbf5fced2
import json
import os
import re
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_generator_stand_in(repo, logdir):
    path = repo / "gen" / "generator" / "generator.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "\n"
        "WRITE_LOG = " + repr(str(logdir / "write_files.log")) + "\n"
        "ASSETS_LOG = " + repr(str(logdir / "check_assets.log")) + "\n"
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
        "    with open(WRITE_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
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
    path.write_text(src)


def write_loop_stand_in(repo, script_path, logdir):
    path = repo / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "ARGS_LOG = " + repr(str(logdir / "loop_args.log")) + "\n"
        "RESULTS_LOG = " + repr(str(logdir / "loop_results.log")) + "\n"
        "\n"
        "\n"
        "class ToolUseUnsupported(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "class _Result:\n"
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
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                            'tools': tools, 'max_turns': max_turns,\n"
        "                            'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds,\n"
        "                            'repo_root': str(repo_root),\n"
        "                            'claude_command': claude_command}, default=str) + '\\n')\n"
        "    with open(SCRIPT) as f:\n"
        "        steps = json.load(f)\n"
        "    count = 0\n"
        "    for name, arguments in steps:\n"
        "        text, is_error = execute(name, arguments)\n"
        "        count += 1\n"
        "        with open(RESULTS_LOG, 'a') as f:\n"
        "            f.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
        "    return _Result('done', [], count + 1, count, 'end_turn', None)\n"
    )
    path.write_text(src)


def write_engine_stand_in(tmp):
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
        "with open(os.path.join(TMP, 'engine.log'), 'a') as f:\n"
        "    f.write(json.dumps(args) + '\\n')\n"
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
        "        with open(cf) as src:\n"
        "            text = src.read()\n"
        "        with open(os.path.join(TMP, 'containerfile.log'), 'a') as out:\n"
        "            out.write(text)\n"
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
    repo = tmp / "repo"
    repo.mkdir()
    logdir = tmp / "logs"
    logdir.mkdir()

    write_generator_stand_in(repo, logdir)

    script_path = tmp / "script.json"
    script = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1"}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    script_path.write_text(json.dumps(script))
    write_loop_stand_in(repo, script_path, logdir)

    engine = write_engine_stand_in(tmp)
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", (str(engine),))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    result = agentic_generator.generate_agentic(bundle, "m", repo_root=repo)

    # check_import's recorded pair
    results_log = logdir / "loop_results.log"
    assert results_log.is_file(), "loop stand-in recorded no tool results"
    records = [json.loads(line) for line in results_log.read_text().splitlines() if line.strip()]
    check_records = [r for r in records if r[0] == "check_import"]
    assert len(check_records) == 1, records
    _, _, text, is_error = check_records[0]
    assert text == "0\nran\n"
    assert not is_error
    assert is_error is False or is_error == 0

    # isolation
    assert field(result, "isolation") == "podman"

    # engine.log
    lines = [json.loads(line) for line in (tmp / "engine.log").read_text().splitlines() if line.strip()]
    run_lines = [ln for ln in lines if ln and ln[0] == "run"]
    assert len(run_lines) == 1, lines
    run = run_lines[0]

    inspect_lines = [ln for ln in lines if ln[:2] == ["image", "inspect"]]
    assert inspect_lines, lines
    tags = [a for a in inspect_lines[0] if a.startswith("localhost/hotdocs-agent:")]
    assert len(tags) == 1, inspect_lines[0]
    image = tags[0]
    h = image[len("localhost/hotdocs-agent:"):]
    assert h

    assert len(run) == 28, run
    assert re.fullmatch(r"hotdocs-[0-9a-f]{12}", run[3]), run[3]

    vol_re = re.compile(r"--volume=(.+)/(bundle|work|scratch|tmp):/sandbox/(bundle|work|scratch|tmp)(:ro)?")
    roots = []
    for arg in run[15:19]:
        m = vol_re.fullmatch(arg)
        assert m, arg
        roots.append(m.group(1))
    assert len(set(roots)) == 1, roots
    R = roots[0]
    assert os.path.isabs(R), R
    assert Path(R).name.startswith("hotdocs-agent-"), R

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
        "--volume=" + R + "/bundle:/sandbox/bundle:ro",
        "--volume=" + R + "/work:/sandbox/work",
        "--volume=" + R + "/scratch:/sandbox/scratch",
        "--volume=" + R + "/tmp:/sandbox/tmp",
        "--workdir=/sandbox",
        "--env=HOME=/sandbox/tmp",
        "--env=TMPDIR=/sandbox/tmp",
        "--env=PYTHONPATH=/sandbox/work",
        "--env=PYTHONDONTWRITEBYTECODE=1",
        "localhost/hotdocs-agent:" + h,
        "python", "-c", "import widget",
    ]
    assert run == expected