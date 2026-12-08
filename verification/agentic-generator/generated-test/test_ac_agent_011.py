# hotdocs-criterion: sha256:bbbce3f39d34c670657a5071fb79f809e7a5a6c7295f683799b3dca58e7ed356
import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SOURCE_TAIL = '''
import json
import os
from dataclasses import dataclass, field


@dataclass
class GenerationResult:
    component_id: str = ""
    spec_bundle_hash: str = ""
    model: str = ""
    prompt_version: str = ""
    cache_hit: bool = False
    files: dict = field(default_factory=dict)
    model_call_error: object = None
    refused: object = None
    retry_feedback: object = None
    mode: str = "single"
    transcript_sha256: object = None
    turns: int = 1
    tool_calls: int = 0
    isolation: object = None


def _record(name, payload):
    with open(os.path.join(LOG_DIR, name), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, sort_keys=True, default=str) + "\\n")


def check_write_allowed(bundle, repo_root=None):
    return None


def render_prompt_sections(bundle, retry_feedback=None):
    return [("Spec", "SPEC TEXT"), ("Component interface", "IFACE TEXT")]


def write_files(component_id, files, repo_root=None):
    _record("write_files.log", [component_id, files, str(repo_root)])


def check_assets(component_id, files, repo_root=None):
    _record("check_assets.log", [component_id, files, str(repo_root)])
    for content in files.values():
        if "bad" in content:
            return ("malformed_layout", ["static/app.txt: bad"])
    return (None, [])


def check_asset_environment(component_id, repo_root=None):
    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), "NO_ENV")):
        return ("environment", ["fake needs fakeprog >= 2"])
    return (None, [])
'''


LOOP_SOURCE_TAIL = '''
import json
from dataclasses import dataclass, field


@dataclass
class ToolLoopResult:
    text: str = ""
    transcript: list = field(default_factory=list)
    turns: int = 0
    tool_calls: int = 0
    stop: str = "end_turn"
    model_call_error: object = None

    def to_dict(self):
        return {
            "text": self.text,
            "transcript": self.transcript,
            "turns": self.turns,
            "tool_calls": self.tool_calls,
            "stop": self.stop,
            "model_call_error": self.model_call_error,
        }


def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,
                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,
                  claude_command="claude"):
    with open(LOOP_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({
            "model": model,
            "tools": [t["name"] for t in tools],
            "max_turns": max_turns,
            "max_tool_calls": max_tool_calls,
            "wall_seconds": wall_seconds,
            "claude_command": claude_command,
        }) + "\\n")
    with open(SCRIPT_PATH, encoding="utf-8") as fh:
        steps = json.load(fh)
    calls = 0
    for step in steps:
        text, is_error = execute(step["name"], step["arguments"])
        calls += 1
        with open(RESULTS_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps([step["name"], step["arguments"], text, is_error]) + "\\n")
    return ToolLoopResult(
        text="done",
        transcript=[{"role": "user", "content": prompt}],
        turns=1,
        tool_calls=calls,
        stop="end_turn",
        model_call_error=None,
    )
'''


ENGINE_SOURCE_TAIL = '''
import json
import os
import sys

args = sys.argv[1:]
with open(os.path.join(BASE, "engine.log"), "a", encoding="utf-8") as fh:
    fh.write(json.dumps(args) + "\\n")

if args[:1] == ["--version"]:
    print("podman version 6.2.1")
    sys.exit(0)
if args[:1] == ["info"]:
    sys.exit(0)
if args[:2] == ["image", "inspect"]:
    sys.exit(1 if os.path.exists(os.path.join(BASE, "NO_IMAGE")) else 0)
if args[:1] == ["build"]:
    i = args.index("--file")
    with open(args[i + 1], encoding="utf-8", newline="") as fh:
        text = fh.read()
    with open(os.path.join(BASE, "containerfile.log"), "a", encoding="utf-8", newline="") as fh:
        fh.write(text)
    if os.path.exists(os.path.join(BASE, "BUILD_FAILS")):
        print("step 1")
        print("boom")
        sys.stdout.flush()
        sys.exit(1)
    sys.exit(0)
if args[:1] == ["run"]:
    print("ran")
    sys.exit(0)
sys.exit(0)
'''


def _setup(tmp_path, monkeypatch, no_image, build_fails):
    repo = tmp_path / "repo"
    (repo / "gen" / "generator").mkdir(parents=True)
    (repo / "gen" / "llm-tool-endpoint").mkdir(parents=True)

    gen_src = "LOG_DIR = " + repr(str(tmp_path)) + "\n" + GENERATOR_SOURCE_TAIL
    (repo / "gen" / "generator" / "generator.py").write_text(gen_src, encoding="utf-8")

    script = tmp_path / "script.json"
    script.write_text("[]", encoding="utf-8")
    loop_src = (
        "LOOP_LOG = " + repr(str(tmp_path / "loop.log")) + "\n"
        + "SCRIPT_PATH = " + repr(str(script)) + "\n"
        + "RESULTS_LOG = " + repr(str(tmp_path / "loop_results.log")) + "\n"
        + LOOP_SOURCE_TAIL
    )
    (repo / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py").write_text(loop_src, encoding="utf-8")

    bindir = tmp_path / "bin"
    bindir.mkdir()
    engine = bindir / "engine"
    engine_src = "#!" + sys.executable + "\n" + "BASE = " + repr(str(tmp_path)) + "\n" + ENGINE_SOURCE_TAIL
    engine.write_text(engine_src, encoding="utf-8")
    os.chmod(engine, 0o755)

    if no_image:
        (tmp_path / "NO_IMAGE").write_text("", encoding="utf-8")
    if build_fails:
        (tmp_path / "BUILD_FAILS").write_text("", encoding="utf-8")

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", (str(engine),))
    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }
    return repo, bundle


def _engine_lines(tmp_path):
    log = tmp_path / "engine.log"
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _loop_calls(tmp_path):
    log = tmp_path / "loop.log"
    if not log.exists():
        return 0
    return len([line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()])


def test_failed_image_build_ends_generation(tmp_path, monkeypatch):
    import pytest as _pytest

    repo, bundle = _setup(tmp_path, monkeypatch, no_image=True, build_fails=True)

    result = agentic_generator.generate_agentic(bundle, "m", repo_root=repo)

    assert field(result, "model_call_error") == {
        "category": "environment",
        "message": "agentic sandbox: image build failed: boom",
    }
    assert field(result, "mode") == "agentic"
    assert field(result, "turns") == 0
    assert field(result, "tool_calls") == 0
    assert _loop_calls(tmp_path) == 0

    expected_text = (
        "FROM docker.io/library/python:"
        + str(sys.version_info[0]) + "." + str(sys.version_info[1])
        + "-slim\n"
        + "RUN pip install --no-cache-dir pytest==" + _pytest.__version__ + "\n"
    )
    with open(tmp_path / "containerfile.log", encoding="utf-8", newline="") as fh:
        assert fh.read() == expected_text

    h = hashlib.sha256(expected_text.encode("utf-8")).hexdigest()[:12]
    tag = "localhost/hotdocs-agent:" + h

    lines = _engine_lines(tmp_path)
    inspect_line = ["image", "inspect", tag]
    assert inspect_line in lines
    inspect_index = lines.index(inspect_line)

    build_lines = [i for i, line in enumerate(lines) if line and line[0] == "build"]
    assert len(build_lines) >= 1
    build_index = build_lines[0]
    assert build_index > inspect_index
    build = lines[build_index]
    assert len(build) == 6
    d = build[5]
    assert build == ["build", "--tag", tag, "--file", d + "/Containerfile", d]
    assert not os.path.exists(d)


def test_present_image_is_not_built(tmp_path, monkeypatch):
    repo, bundle = _setup(tmp_path, monkeypatch, no_image=False, build_fails=False)

    agentic_generator.generate_agentic(bundle, "m", repo_root=repo)

    lines = _engine_lines(tmp_path)
    assert not any(line and line[0] == "build" for line in lines)
    assert _loop_calls(tmp_path) == 1