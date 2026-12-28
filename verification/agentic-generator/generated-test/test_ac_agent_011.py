# hotdocs-criterion: sha256:5fcaf9c8257658d1beab6041a1892fc1833883fb160400f44dc3ea6271db3dd9
import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SOURCE = (
    "import dataclasses\n"
    "import json\n"
    "from pathlib import Path\n"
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
    "    with open(LOG_DIR + '/' + name, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(payload, default=str) + '\\n')\n"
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


LOOP_SOURCE = (
    "import dataclasses\n"
    "import json\n"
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
    "    with open(LOG_DIR + '/loop.log', 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'model': model,\n"
    "                            'tools': [t.get('name') for t in tools],\n"
    "                            'max_turns': max_turns,\n"
    "                            'max_tool_calls': max_tool_calls}) + '\\n')\n"
    "    with open(SCRIPT_PATH, encoding='utf-8') as f:\n"
    "        script = json.load(f)\n"
    "    calls = 0\n"
    "    for step in script:\n"
    "        calls += 1\n"
    "        text, is_error = execute(step['name'], step['arguments'])\n"
    "        with open(LOG_DIR + '/steps.log', 'a', encoding='utf-8') as f:\n"
    "            f.write(json.dumps([step['name'], step['arguments'], text, is_error]) + '\\n')\n"
    "    return ToolLoopResult(text='done', transcript=[], turns=1,\n"
    "                          tool_calls=calls, stop='end_turn',\n"
    "                          model_call_error=None)\n"
)


def engine_source(tmp):
    return (
        "#!" + sys.executable + "\n"
        "import json\n"
        "import os\n"
        "import sys\n"
        "base = " + repr(str(tmp)) + "\n"
        "args = sys.argv[1:]\n"
        "with open(os.path.join(base, 'engine.log'), 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(args) + '\\n')\n"
        "if args[:1] == ['--version']:\n"
        "    print('podman version 6.2.1')\n"
        "    sys.exit(0)\n"
        "if args[:1] == ['info']:\n"
        "    sys.exit(0)\n"
        "if args[:2] == ['image', 'inspect']:\n"
        "    sys.exit(1 if os.path.exists(os.path.join(base, 'NO_IMAGE')) else 0)\n"
        "if args[:1] == ['build']:\n"
        "    p = args[args.index('--file') + 1]\n"
        "    with open(p, encoding='utf-8', newline='') as src:\n"
        "        text = src.read()\n"
        "    with open(os.path.join(base, 'containerfile.log'), 'a', encoding='utf-8', newline='') as out:\n"
        "        out.write(text)\n"
        "    if os.path.exists(os.path.join(base, 'BUILD_FAILS')):\n"
        "        print('step 1')\n"
        "        print('boom')\n"
        "        sys.stdout.flush()\n"
        "        sys.exit(1)\n"
        "    sys.exit(0)\n"
        "if args[:1] == ['run']:\n"
        "    print('ran')\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n"
    )


def setup(tmp_path, monkeypatch):
    tmp = tmp_path
    repo = tmp / "repo"
    logs = tmp / "logs"
    logs.mkdir()
    script = tmp / "script.json"
    script.write_text("[]", encoding="utf-8")

    gen_dir = repo / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(
        "LOG_DIR = " + repr(str(logs)) + "\n" + GENERATOR_SOURCE, encoding="utf-8"
    )

    loop_dir = repo / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        "LOG_DIR = " + repr(str(logs)) + "\n"
        + "SCRIPT_PATH = " + repr(str(script)) + "\n"
        + LOOP_SOURCE,
        encoding="utf-8",
    )

    assert not (repo / "gen" / "kind-python").exists()

    bin_dir = tmp / "bin"
    bin_dir.mkdir()
    engine = bin_dir / "engine"
    engine.write_text(engine_source(tmp), encoding="utf-8")
    os.chmod(engine, 0o755)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", (str(engine),))
    return tmp, repo, logs


def bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def read_engine_log(tmp):
    path = tmp / "engine.log"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def loop_calls(logs):
    path = logs / "loop.log"
    if not path.exists():
        return 0
    return len([line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()])


def test_failed_image_build_ends_generation_before_loop(tmp_path, monkeypatch):
    tmp, repo, logs = setup(tmp_path, monkeypatch)
    (tmp / "NO_IMAGE").write_text("", encoding="utf-8")
    (tmp / "BUILD_FAILS").write_text("", encoding="utf-8")

    result = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo)

    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "agentic sandbox: image build failed: boom",
    }
    assert field(result, "mode") == "agentic"
    assert field(result, "turns") == 0
    assert field(result, "tool_calls") == 0
    assert loop_calls(logs) == 0

    import pytest as _pytest

    text = (
        "FROM docker.io/library/python:"
        + str(sys.version_info[0]) + "." + str(sys.version_info[1])
        + "-slim\n"
        + "RUN pip install --no-cache-dir pytest==" + _pytest.__version__ + "\n"
    )
    containerfile_log = tmp / "containerfile.log"
    assert containerfile_log.exists()
    with open(containerfile_log, encoding="utf-8", newline="") as f:
        assert f.read() == text

    h = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    tag = "localhost/hotdocs-agent:" + h

    lines = read_engine_log(tmp)
    inspect_line = ["image", "inspect", tag]
    assert inspect_line in lines, lines
    i = lines.index(inspect_line)
    later_builds = [line for line in lines[i + 1:] if line and line[0] == "build"]
    assert len(later_builds) >= 1, lines
    build_line = later_builds[0]
    assert len(build_line) == 6, build_line
    d = build_line[-1]
    assert isinstance(d, str) and d
    assert build_line == ["build", "--tag", tag, "--file", d + "/Containerfile", d]
    assert not os.path.exists(d)


def test_present_image_is_not_built_and_loop_runs(tmp_path, monkeypatch):
    tmp, repo, logs = setup(tmp_path, monkeypatch)
    assert not (tmp / "NO_IMAGE").exists()
    assert not (tmp / "BUILD_FAILS").exists()

    agentic_generator.generate_agentic(bundle(), "m", repo_root=repo)

    lines = read_engine_log(tmp)
    assert not any(line and line[0] == "build" for line in lines), lines
    assert loop_calls(logs) == 1