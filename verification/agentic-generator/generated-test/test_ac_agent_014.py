# hotdocs-criterion: sha256:86f05cbb8cde0c554dbd37ef6b2ae4b2e0474b07cab0ab1da4a769602ea45cc4
import json
import os
from pathlib import Path

import agentic_generator


MARK = "AGENT_FIX_MARK"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_BODY = r'''
import json
from dataclasses import dataclass, field
from pathlib import Path


def _log(kind, payload):
    with open(GEN_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, "payload": payload}) + "\n")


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
    _log("write_files", {"component_id": component_id, "files": dict(files),
                         "repo_root": None if repo_root is None else str(repo_root)})


def check_assets(component_id, files, repo_root=None):
    _log("check_assets", {"component_id": component_id, "files": dict(files),
                          "repo_root": None if repo_root is None else str(repo_root)})
    if any("bad" in content for content in files.values()):
        return ("malformed_layout", ["static/app.txt: bad"])
    return (None, [])


def check_asset_environment(component_id, repo_root=None):
    if repo_root is not None and (Path(repo_root) / "NO_ENV").exists():
        return ("environment", ["fake needs fakeprog >= 2"])
    return (None, [])
'''


LOOP_BODY = r'''
import dataclasses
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
        return dataclasses.asdict(self)


def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,
                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,
                  claude_command="claude"):
    with open(ARGS_LOG, "w", encoding="utf-8") as f:
        json.dump({
            "system": system,
            "prompt": prompt,
            "model": model,
            "tools": [t.get("name") for t in tools],
            "max_turns": max_turns,
            "max_tool_calls": max_tool_calls,
            "wall_seconds": wall_seconds,
            "repo_root": None if repo_root is None else str(repo_root),
            "claude_command": claude_command,
        }, f)
    with open(SCRIPT, encoding="utf-8") as f:
        steps = json.load(f)
    listed = []
    count = 0
    for step in steps:
        if step["name"] == "__read_listed__":
            calls = [("read_file", {"path": p}) for p in listed]
        else:
            calls = [(step["name"], step["arguments"])]
        for name, arguments in calls:
            result = execute(name, arguments)
            text, is_error = result[0], result[1]
            count += 1
            with open(CALLS_LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps({"name": name, "arguments": arguments,
                                    "text": text, "is_error": bool(is_error)}) + "\n")
            if name == "list_files" and not is_error:
                listed = [line for line in text.split("\n") if line]
    return ToolLoopResult(
        text="done",
        transcript=[{"role": "user", "content": prompt}],
        turns=1,
        tool_calls=count,
        stop="end_turn",
        model_call_error=None,
    )
'''


def test_ac_agent_014(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    widget = repo_root / "specs" / "components" / "widget"
    (widget / "acceptance" / "fixtures").mkdir(parents=True)
    (widget / "acceptance" / "AC-WIDGET-001.md").write_text(MARK + " = 1\n", encoding="utf-8")
    (widget / "testing.md").write_text(MARK + " = 1\n", encoding="utf-8")
    (widget / "acceptance" / "fixtures" / "helper.py").write_text(MARK + " = 1\n", encoding="utf-8")

    logs = tmp_path / "logs"
    logs.mkdir()
    gen_log = logs / "generator.log"
    args_log = logs / "loop_args.json"
    calls_log = logs / "loop_calls.jsonl"
    script_path = logs / "script.json"

    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(
        "GEN_LOG = " + repr(str(gen_log)) + "\n" + GENERATOR_BODY, encoding="utf-8"
    )

    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        "ARGS_LOG = " + repr(str(args_log)) + "\n"
        + "CALLS_LOG = " + repr(str(calls_log)) + "\n"
        + "SCRIPT = " + repr(str(script_path)) + "\n"
        + LOOP_BODY,
        encoding="utf-8",
    )

    outside_path = "../specs/components/widget/acceptance/fixtures/helper.py"
    scratch_test = (
        "def test_f():\n"
        "    import hotdocs_fixtures\n"
        "    assert hotdocs_fixtures is not None\n"
    )
    script = [
        {"name": "list_files", "arguments": {"path": "bundle"}},
        {"name": "__read_listed__", "arguments": {}},
        {"name": "read_file", "arguments": {"path": outside_path}},
        {"name": "write_file", "arguments": {"path": "work/widget.py", "content": "A = 1"}},
        {"name": "write_file", "arguments": {"path": "scratch/test_f.py", "content": scratch_test}},
        {"name": "run_scratch_tests", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path.write_text(json.dumps(script), encoding="utf-8")

    fx = tmp_path / "fx"
    (fx / "hotdocs_fixtures").mkdir(parents=True)
    (fx / "hotdocs_fixtures" / "__init__.py").write_text("", encoding="utf-8")
    existing = os.environ.get("PYTHONPATH")
    monkeypatch.setenv(
        "PYTHONPATH", str(fx) + ((os.pathsep + existing) if existing else "")
    )

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    result = agentic_generator.generate_agentic(
        bundle, "m", repo_root=repo_root, allow_unisolated_exec=True
    )
    assert result is not None

    assert args_log.is_file(), "loop stand-in was never called"
    loop_args = json.loads(args_log.read_text(encoding="utf-8"))
    assert MARK not in loop_args["system"]
    assert MARK not in loop_args["prompt"]

    assert calls_log.is_file(), "loop stand-in recorded no tool calls"
    calls = [
        json.loads(line)
        for line in calls_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    for call in calls:
        assert MARK not in call["text"], call

    # Sanity: the bundle was listed and its files read.
    list_calls = [c for c in calls if c["name"] == "list_files"]
    assert len(list_calls) == 1
    assert not list_calls[0]["is_error"], list_calls[0]
    bundle_reads = [
        c for c in calls
        if c["name"] == "read_file" and c["arguments"].get("path", "").startswith("bundle/")
    ]
    assert len(bundle_reads) >= 1

    outside_reads = [
        c for c in calls
        if c["name"] == "read_file" and c["arguments"].get("path") == outside_path
    ]
    assert len(outside_reads) == 1
    assert outside_reads[0]["is_error"] is True
    assert outside_reads[0]["text"].startswith("path not allowed:"), outside_reads[0]

    scratch_runs = [c for c in calls if c["name"] == "run_scratch_tests"]
    assert len(scratch_runs) == 1
    run_text = scratch_runs[0]["text"]
    assert not run_text.startswith("0\n"), run_text
    assert "hotdocs_fixtures" in run_text, run_text