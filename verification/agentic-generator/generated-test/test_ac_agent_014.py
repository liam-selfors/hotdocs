# hotdocs-criterion: sha256:e41bfccee2204532f4a021cf872410463cd97fabe62d8584aa48273f8cbab692
import json
import sys
from pathlib import Path

import agentic_generator


MARK = "AGENT_FIX_MARK"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_BODY = r'''
import json
import os
from dataclasses import dataclass, field


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, default=str) + "\n")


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


def check_write_allowed(bundle, repo_root=None):
    return None


def render_prompt_sections(bundle, retry_feedback=None):
    return [("Spec", "SPEC TEXT"), ("Component interface", "IFACE TEXT")]


def write_files(component_id, files, repo_root=None):
    _log(["write_files", component_id, files, str(repo_root)])


def check_assets(component_id, files, repo_root=None):
    _log(["check_assets", component_id, files, str(repo_root)])
    for content in files.values():
        if "bad" in content:
            return ("malformed_layout", ["static/app.txt: bad"])
    return (None, [])


def check_asset_environment(component_id, repo_root=None):
    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), "NO_ENV")):
        return ("environment", ["fake needs fakeprog >= 2"])
    return (None, [])
'''


LOOP_BODY = r'''
import json
from dataclasses import dataclass, field


@dataclass
class ToolLoopResult:
    text: str = ""
    transcript: list = field(default_factory=list)
    turns: int = 1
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
    with open(ARGS_LOG, "w", encoding="utf-8") as f:
        json.dump({"system": system, "prompt": prompt, "model": model,
                   "tools": tools, "repo_root": str(repo_root)}, f, default=str)
    with open(SCRIPT, encoding="utf-8") as f:
        steps = json.load(f)
    count = [0]

    def call(name, arguments):
        text, is_error = execute(name, arguments)
        count[0] += 1
        with open(CALLS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps([name, arguments, text, bool(is_error)]) + "\n")
        return text, is_error

    last_list = ""
    for step in steps:
        if step.get("read_listed"):
            for p in [line for line in last_list.split("\n") if line]:
                call("read_file", {"path": p})
            continue
        text, is_error = call(step["name"], step["arguments"])
        if step["name"] == "list_files":
            last_list = text
    return ToolLoopResult(text="done", transcript=[], turns=1,
                          tool_calls=count[0], stop="end_turn",
                          model_call_error=None)
'''


def test_ac_agent_014(tmp_path, monkeypatch):
    repo_root = tmp_path
    logs = tmp_path / "logs"
    logs.mkdir()
    gen_log = logs / "generator.log"
    args_log = logs / "loop_args.json"
    calls_log = logs / "calls.log"
    script_path = logs / "script.json"

    # Generator stand-in
    gdir = repo_root / "gen" / "generator"
    gdir.mkdir(parents=True)
    (gdir / "generator.py").write_text(
        "LOG = " + repr(str(gen_log)) + "\n" + GENERATOR_BODY, encoding="utf-8"
    )

    # Loop stand-in
    ldir = repo_root / "gen" / "llm-tool-endpoint"
    ldir.mkdir(parents=True)
    (ldir / "llm_tool_endpoint.py").write_text(
        "SCRIPT = " + repr(str(script_path)) + "\n"
        + "ARGS_LOG = " + repr(str(args_log)) + "\n"
        + "CALLS_LOG = " + repr(str(calls_log)) + "\n"
        + LOOP_BODY,
        encoding="utf-8",
    )

    # Criterion, test spec and fixture files holding the marker
    widget = repo_root / "specs" / "components" / "widget"
    (widget / "acceptance" / "fixtures").mkdir(parents=True)
    (widget / "acceptance" / "AC-WIDGET-001.md").write_text(MARK + " = 1\n", encoding="utf-8")
    (widget / "testing.md").write_text(MARK + " = 1\n", encoding="utf-8")
    (widget / "acceptance" / "fixtures" / "helper.py").write_text(MARK + " = 1\n", encoding="utf-8")

    # Script
    test_src = (
        "import hotdocs_fixtures\n"
        "\n"
        "\n"
        "def test_f():\n"
        "    assert hotdocs_fixtures is not None\n"
    )
    fixture_read_path = "../specs/components/widget/acceptance/fixtures/helper.py"
    script = [
        {"name": "list_files", "arguments": {"path": "bundle"}},
        {"read_listed": True},
        {"name": "read_file", "arguments": {"path": fixture_read_path}},
        {"name": "write_file", "arguments": {"path": "work/widget.py", "content": "A = 1"}},
        {"name": "write_file", "arguments": {"path": "scratch/test_f.py", "content": test_src}},
        {"name": "run_scratch_tests", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path.write_text(json.dumps(script), encoding="utf-8")

    # A directory holding hotdocs_fixtures, named by PYTHONPATH
    fixdir = tmp_path / "fixpkg"
    (fixdir / "hotdocs_fixtures").mkdir(parents=True)
    (fixdir / "hotdocs_fixtures" / "__init__.py").write_text("X = 1\n", encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(fixdir))

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    agentic_generator.generate_agentic(
        bundle, "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    # The loop ran
    assert args_log.is_file()
    assert calls_log.is_file()
    loop_args = json.loads(args_log.read_text(encoding="utf-8"))
    calls = [json.loads(line) for line in calls_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert calls

    # Neither system text nor prompt contains the marker
    assert MARK not in str(loop_args["system"])
    assert MARK not in str(loop_args["prompt"])

    # No recorded result contains the marker
    for name, arguments, text, is_error in calls:
        assert MARK not in text, (name, arguments, text)

    # The bundle listing was read
    list_calls = [c for c in calls if c[0] == "list_files"]
    assert list_calls
    assert list_calls[0][3] is False

    # The read of "../specs/..." is an error starting "path not allowed:"
    bad_reads = [c for c in calls if c[0] == "read_file" and c[1].get("path") == fixture_read_path]
    assert len(bad_reads) == 1
    _, _, text, is_error = bad_reads[0]
    assert is_error is True
    assert text.startswith("path not allowed:"), text

    # run_scratch_tests failed because hotdocs_fixtures is not importable
    runs = [c for c in calls if c[0] == "run_scratch_tests"]
    assert len(runs) == 1
    run_text = runs[0][2]
    assert not run_text.startswith("0\n"), run_text
    assert "hotdocs_fixtures" in run_text, run_text