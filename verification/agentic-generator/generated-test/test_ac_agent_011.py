# hotdocs-criterion: sha256:7027f5a736eaf7424362043b4441ddc825d74948553bacba967066d4e5d10124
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
    "import json\n"
    "from dataclasses import dataclass, field\n"
    "from pathlib import Path\n"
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
    "def _log(name, payload):\n"
    "    p = Path(__file__).resolve().parent / name\n"
    "    with open(p, 'a', encoding='utf-8') as f:\n"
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


def loop_source(called_log, script_path, results_log):
    return (
        "import json\n"
        "\n"
        "CALLED_LOG = " + repr(str(called_log)) + "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "RESULTS_LOG = " + repr(str(results_log)) + "\n"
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
        "    with open(CALLED_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                            'tools': tools, 'max_turns': max_turns,\n"
        "                            'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds,\n"
        "                            'repo_root': str(repo_root),\n"
        "                            'claude_command': claude_command}, default=str) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as f:\n"
        "        steps = json.load(f)\n"
        "    calls = 0\n"
        "    for step in steps:\n"
        "        name, arguments = step[0], step[1]\n"
        "        calls += 1\n"
        "        text, is_error = execute(name, arguments)\n"
        "        with open(RESULTS_LOG, 'a', encoding='utf-8') as f:\n"
        "            f.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
        "    return _Result('done', [], 1, calls, 'end_turn', None)\n"
    )


def engine_source(tmp):
    return (
        "#!" + sys.executable + "\n"
        "import json\n"
        "import sys\n"
        "from pathlib import Path\n"
        "\n"
        "TMP = Path(" + repr(str(tmp)) + ")\n"
        "args = sys.argv[1:]\n"
        "with open(TMP / 'engine.log', 'a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(args) + '\\n')\n"
        "if args[:1] == ['--version']:\n"
        "    print('podman version 6.2.1')\n"
        "    sys.exit(0)\n"
        "if args[:1] == ['info']:\n"
        "    sys.exit(0)\n"
        "if args[:2] == ['image', 'inspect']:\n"
        "    sys.exit(1 if (TMP / 'NO_IMAGE').exists() else 0)\n"
        "if args[:1] == ['build']:\n"
        "    i = args.index('--file')\n"
        "    with open(args[i + 1], encoding='utf-8', newline='') as f:\n"
        "        text = f.read()\n"
        "    with open(TMP / 'containerfile.log', 'a', encoding='utf-8', newline='') as f:\n"
        "        f.write(text)\n"
        "    if (TMP / 'BUILD_FAILS').exists():\n"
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
    repo = tmp_path / "repo"
    gen_dir = repo / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(GENERATOR_SOURCE, encoding="utf-8")

    loop_dir = repo / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    called_log = tmp_path / "loop_called.log"
    script_path = tmp_path / "script.json"
    results_log = tmp_path / "loop_results.log"
    script_path.write_text("[]", encoding="utf-8")
    (loop_dir / "llm_tool_endpoint.py").write_text(
        loop_source(called_log, script_path, results_log), encoding="utf-8"
    )

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    engine = bin_dir / "engine"
    engine.write_text(engine_source(tmp_path), encoding="utf-8")
    os.chmod(engine, 0o755)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", (str(engine),))
    return repo, called_log


def bundle():
    return {"component_id": "comp-widget", "spec_bundle_hash": "sha256:abc", "hint_code": None}


def read_engine_log(tmp_path):
    p = tmp_path / "engine.log"
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def loop_calls(called_log):
    if not called_log.exists():
        return 0
    return len([l for l in called_log.read_text(encoding="utf-8").splitlines() if l.strip()])


def test_failed_image_build_ends_generation(tmp_path, monkeypatch):
    repo, called_log = setup(tmp_path, monkeypatch)
    assert not (repo / "gen" / "kind-python").exists()
    (tmp_path / "NO_IMAGE").write_text("", encoding="utf-8")
    (tmp_path / "BUILD_FAILS").write_text("", encoding="utf-8")

    result = agentic_generator.generate_agentic(bundle(), "m", repo_root=repo)

    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "agentic sandbox: image build failed: boom",
    }
    assert field(result, "mode") == "agentic"
    assert field(result, "turns") == 0
    assert field(result, "tool_calls") == 0
    assert loop_calls(called_log) == 0

    major, minor = sys.version_info[0], sys.version_info[1]
    expected_text = (
        "FROM docker.io/library/python:" + str(major) + "." + str(minor) + "-slim\n"
        "RUN pip install --no-cache-dir pytest==" + pytest.__version__ + "\n"
    )
    containerfile_log = (tmp_path / "containerfile.log").read_bytes().decode("utf-8")
    assert containerfile_log == expected_text

    h = hashlib.sha256(expected_text.encode("utf-8")).hexdigest()[:12]
    tag = "localhost/hotdocs-agent:" + h

    lines = read_engine_log(tmp_path)
    inspect_line = ["image", "inspect", tag]
    assert inspect_line in lines, lines
    inspect_index = lines.index(inspect_line)
    builds = [
        (i, line) for i, line in enumerate(lines)
        if i > inspect_index and line[:1] == ["build"]
    ]
    assert builds, lines
    _, build_line = builds[0]
    assert len(build_line) == 6, build_line
    d = build_line[5]
    assert build_line == ["build", "--tag", tag, "--file", d + "/Containerfile", d]
    assert not os.path.exists(d)


def test_present_image_is_not_built(tmp_path, monkeypatch):
    repo, called_log = setup(tmp_path, monkeypatch)
    assert not (tmp_path / "NO_IMAGE").exists()
    assert not (tmp_path / "BUILD_FAILS").exists()

    agentic_generator.generate_agentic(bundle(), "m", repo_root=repo)

    lines = read_engine_log(tmp_path)
    assert not any(line[:1] == ["build"] for line in lines), lines
    assert loop_calls(called_log) == 1