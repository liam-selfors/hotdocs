# hotdocs-criterion: sha256:8b3148d564dd7826399c1b45aa8484c2a0896df3fe873238e473bda0c1e44bc4
import json
import os
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_SRC_BODY = '''
import json
from dataclasses import dataclass, field
from pathlib import Path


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
    with open(WRITE_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"component_id": component_id, "files": dict(files),
                            "repo_root": None if repo_root is None else str(repo_root)}) + "\\n")


def check_assets(component_id, files, repo_root=None):
    with open(CHECK_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"component_id": component_id, "files": dict(files),
                            "repo_root": None if repo_root is None else str(repo_root)}) + "\\n")
    for content in files.values():
        if "bad" in content:
            return ("malformed_layout", ["static/app.txt: bad"])
    return (None, [])


def check_asset_environment(component_id, repo_root=None):
    if repo_root is not None and (Path(repo_root) / "NO_ENV").exists():
        return ("environment", ["fake needs fakeprog >= 2"])
    return (None, [])
'''


LOOP_SRC_BODY = '''
import json


class _LoopResult:
    def __init__(self, text, transcript, turns, tool_calls, stop, model_call_error):
        self.text = text
        self.transcript = transcript
        self.turns = turns
        self.tool_calls = tool_calls
        self.stop = stop
        self.model_call_error = model_call_error

    def to_dict(self):
        return {"text": self.text, "transcript": self.transcript, "turns": self.turns,
                "tool_calls": self.tool_calls, "stop": self.stop,
                "model_call_error": self.model_call_error}


def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,
                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,
                  claude_command="claude"):
    with open(CALLS_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"system": system, "prompt": prompt, "model": model,
                            "tools": tools, "max_turns": max_turns,
                            "max_tool_calls": max_tool_calls,
                            "wall_seconds": wall_seconds,
                            "repo_root": None if repo_root is None else str(repo_root),
                            "claude_command": claude_command}, default=str) + "\\n")
    with open(SCRIPT_PATH, "r", encoding="utf-8") as f:
        steps = json.load(f)
    transcript = [{"role": "user", "content": prompt}]
    count = 0
    for step in steps:
        name = step[0]
        arguments = step[1]
        text, is_error = execute(name, arguments)
        count += 1
        with open(RESULTS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps([name, arguments, text, is_error]) + "\\n")
        transcript.append({"role": "assistant", "content": [{"type": "tool_use", "name": name, "input": arguments}]})
        transcript.append({"role": "user", "content": [{"type": "tool_result", "content": text, "is_error": is_error}]})
    transcript.append({"role": "assistant", "content": "done"})
    return _LoopResult("done", transcript, len(steps) + 1, count, "end_turn", None)
'''


def _setup(root, app_content):
    root.mkdir(parents=True, exist_ok=True)
    logs = root / "logs"
    logs.mkdir()
    write_log = logs / "write_files.log"
    check_log = logs / "check_assets.log"
    calls_log = logs / "loop_calls.log"
    results_log = logs / "loop_results.log"
    script_path = logs / "script.json"

    gen_dir = root / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(
        "WRITE_LOG = " + repr(str(write_log)) + "\n"
        + "CHECK_LOG = " + repr(str(check_log)) + "\n"
        + GENERATOR_SRC_BODY,
        encoding="utf-8",
    )

    loop_dir = root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    (loop_dir / "llm_tool_endpoint.py").write_text(
        "SCRIPT_PATH = " + repr(str(script_path)) + "\n"
        + "CALLS_LOG = " + repr(str(calls_log)) + "\n"
        + "RESULTS_LOG = " + repr(str(results_log)) + "\n"
        + LOOP_SRC_BODY,
        encoding="utf-8",
    )

    script = [
        ["write_file", {"path": "work/widget_maker.py", "content": "A = 1"}],
        ["write_file", {"path": "work/static/app.txt", "content": app_content}],
        ["finish", {"summary": "done"}],
    ]
    script_path.write_text(json.dumps(script), encoding="utf-8")
    return {
        "write_log": write_log,
        "check_log": check_log,
        "calls_log": calls_log,
        "results_log": results_log,
    }


def _read_lines(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _bundle():
    return {
        "component_id": "comp-widget-maker",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }


def _same_path(a, b):
    return os.path.realpath(str(a)) == os.path.realpath(str(b))


def _assert_script_ran(logs):
    results = _read_lines(logs["results_log"])
    assert len(results) == 3, results
    for name, arguments, text, is_error in results:
        assert is_error is False, (name, arguments, text)


def test_ac_agent_010_bad_asset_is_malformed_layout(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    root = tmp_path / "repo"
    logs = _setup(root, "bad")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=root)

    _assert_script_ran(logs)
    assert field(result, "model_call_error") == {
        "category": "malformed_layout",
        "message": "static/app.txt: bad",
    }
    assert field(result, "files") == {}
    assert field(result, "mode") == "agentic"
    assert _read_lines(logs["write_log"]) == []

    checks = _read_lines(logs["check_log"])
    assert len(checks) == 1, checks
    assert checks[0]["component_id"] == "comp-widget-maker"
    assert checks[0]["files"] == {"widget_maker.py": "A = 1", "static/app.txt": "bad"}
    assert checks[0]["repo_root"] is not None
    assert _same_path(checks[0]["repo_root"], root)


def test_ac_agent_010_good_asset_is_written(tmp_path, monkeypatch):
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    root = tmp_path / "repo"
    logs = _setup(root, "ok")

    result = agentic_generator.generate_agentic(_bundle(), "m", repo_root=root)

    _assert_script_ran(logs)
    expected = {"widget_maker.py": "A = 1", "static/app.txt": "ok"}
    assert field(result, "files") == expected
    assert field(result, "model_call_error") is None
    assert field(result, "mode") == "agentic"

    writes = _read_lines(logs["write_log"])
    assert len(writes) == 1, writes
    assert writes[0]["component_id"] == "comp-widget-maker"
    assert writes[0]["files"] == expected
    assert writes[0]["repo_root"] is not None
    assert _same_path(writes[0]["repo_root"], root)