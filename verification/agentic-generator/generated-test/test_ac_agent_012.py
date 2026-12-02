# hotdocs-criterion: sha256:8014cc797caa7e8f5408b041039cf3747daf86e26cafb991f2f22bbaf5efa3b8
import json
import os
import re
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _generator_stand_in(repo_root, log_dir):
    src = (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "\n"
        "LOG_DIR = " + repr(str(log_dir)) + "\n"
        "\n"
        "\n"
        "def _log(name, obj):\n"
        "    with open(os.path.join(LOG_DIR, name), 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(obj, default=str) + '\\n')\n"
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
        "    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), 'NO_ENV')):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", src)


def _loop_stand_in(repo_root, script_path, args_log, calls_log):
    src = (
        "import json\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "ARGS_LOG = " + repr(str(args_log)) + "\n"
        "CALLS_LOG = " + repr(str(calls_log)) + "\n"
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
        "    with open(ARGS_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                            'tools': tools, 'max_turns': max_turns,\n"
        "                            'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds,\n"
        "                            'repo_root': str(repo_root),\n"
        "                            'claude_command': claude_command}, default=str) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as f:\n"
        "        steps = json.load(f)\n"
        "    count = 0\n"
        "    for step in steps:\n"
        "        count += 1\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        with open(CALLS_LOG, 'a', encoding='utf-8') as f:\n"
        "            f.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')\n"
        "    return ToolLoopResult('done', [], len(steps), count, 'end_turn', None)\n"
    )
    _write(repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py", src)


def _engine_stand_in(tmp):
    engine = tmp / "bin" / "engine"
    src = (
        "#!" + sys.executable + "\n"
        "import json\n"
        "import os\n"
        "import sys\n"
        "\n"
        "TMP = " + repr(str(tmp)) + "\n"
        "args = sys.argv[1:]\n"
        "with open(os.path.join(TMP, 'engine.log'), 'a', encoding='utf-8') as f:\n"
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
        "        with open(cf, encoding='utf-8') as src:\n"
        "            text = src.read()\n"
        "        with open(os.path.join(TMP, 'containerfile.log'), 'a', encoding='utf-8') as f:\n"
        "            f.write(text)\n"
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
    _write(engine, src)
    os.chmod(engine, 0o755)
    return engine


def test_ac_agent_012(tmp_path, monkeypatch):
    tmp = tmp_path
    repo_root = tmp / "repo"
    repo_root.mkdir()
    logs = tmp / "logs"
    logs.mkdir()

    _generator_stand_in(repo_root, logs)

    script_path = tmp / "script.json"
    script_path.write_text(
        json.dumps(
            [
                {"name": "write_file", "arguments": {"path": "work/widget.py", "content": "A = 1"}},
                {"name": "check_import", "arguments": {}},
                {"name": "finish", "arguments": {"summary": "done"}},
            ]
        ),
        encoding="utf-8",
    )
    args_log = logs / "loop_args.log"
    calls_log = logs / "loop_calls.log"
    _loop_stand_in(repo_root, script_path, args_log, calls_log)

    engine = _engine_stand_in(tmp)
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", (str(engine),))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    result = agentic_generator.generate_agentic(bundle, "m", repo_root=repo_root)

    # check_import's recorded (text, is_error) pair
    calls = [json.loads(line) for line in calls_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    check_calls = [c for c in calls if c[0] == "check_import"]
    assert len(check_calls) == 1, calls
    assert (check_calls[0][2], check_calls[0][3]) == ("0\nran\n", False)

    # isolation
    assert field(result, "isolation") == "podman"

    # engine log
    lines = [
        json.loads(line)
        for line in (tmp / "engine.log").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    inspect_lines = [l for l in lines if l[:2] == ["image", "inspect"]]
    assert inspect_lines, lines
    tag = inspect_lines[0][-1]
    assert re.fullmatch(r"localhost/hotdocs-agent:[0-9a-f]{12}", tag), tag

    run_lines = [l for l in lines if l and l[0] == "run"]
    assert len(run_lines) == 1, lines
    run = run_lines[0]

    assert len(run) > 3
    name = run[3]
    assert re.fullmatch(r"hotdocs-[0-9a-f]{12}", name), name

    bundle_vol = [a for a in run if a.startswith("--volume=") and a.endswith("/bundle:/sandbox/bundle:ro")]
    assert len(bundle_vol) == 1, run
    root = bundle_vol[0][len("--volume="):-len("/bundle:/sandbox/bundle:ro")]
    assert os.path.isabs(root), root
    assert Path(root).name.startswith("hotdocs-agent-"), root

    expected = [
        "run", "--rm", "--name", name, "--pull=never",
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