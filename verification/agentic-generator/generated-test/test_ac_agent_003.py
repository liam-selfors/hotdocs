# hotdocs-criterion: sha256:cd8d4f1ff8908a7a9ccb0925dbe470733adb4538ddf65a4b2b9db36a8e7a2dff
import json
from pathlib import Path

import agentic_generator


GENERATOR_SOURCE = '''
import dataclasses
import json
from pathlib import Path

HERE = Path(__file__).parent
LOG = HERE / "calls.log"


def _log(entry):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, default=str) + "\\n")


@dataclasses.dataclass
class GenerationResult:
    component_id: str = ""
    spec_bundle_hash: str = ""
    model: str = ""
    prompt_version: str = ""
    cache_hit: bool = False
    files: dict = dataclasses.field(default_factory=dict)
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
    if repo_root is not None and (Path(repo_root) / "NO_ENV").exists():
        return ("environment", ["fake needs fakeprog >= 2"])
    return (None, [])
'''


LOOP_SOURCE = '''
import json
from pathlib import Path

HERE = Path(__file__).parent


class ToolLoopResult:
    def __init__(self, text, transcript, turns, tool_calls, stop, model_call_error):
        self.text = text
        self.transcript = transcript
        self.turns = turns
        self.tool_calls = tool_calls
        self.stop = stop
        self.model_call_error = model_call_error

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
    with open(HERE / "args.log", "a", encoding="utf-8") as f:
        f.write(json.dumps({
            "system": system,
            "prompt": prompt,
            "model": model,
            "tools": tools,
            "max_turns": max_turns,
            "max_tool_calls": max_tool_calls,
            "wall_seconds": wall_seconds,
            "repo_root": None if repo_root is None else str(repo_root),
            "claude_command": claude_command,
        }, default=str) + "\\n")
    script = json.loads((HERE / "script.json").read_text(encoding="utf-8"))
    count = 0
    for step in script:
        text, is_error = execute(step["name"], step["arguments"])
        count += 1
        with open(HERE / "results.log", "a", encoding="utf-8") as f:
            f.write(json.dumps([step["name"], step["arguments"], text, is_error]) + "\\n")
    return ToolLoopResult("done", [], 1, count, "end_turn", None)
'''


def test_ac_agent_003_tool_results_in_order(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    gen_dir = repo_root / "gen" / "generator"
    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    gen_dir.mkdir(parents=True)
    loop_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(GENERATOR_SOURCE, encoding="utf-8")
    (loop_dir / "llm_tool_endpoint.py").write_text(LOOP_SOURCE, encoding="utf-8")

    script = [
        {"name": "write_file", "arguments": {"path": "work/a.py", "content": "x = 1"}},
        {"name": "read_file", "arguments": {"path": "work/a.py"}},
        {"name": "read_file", "arguments": {"path": "/etc/hosts"}},
        {"name": "read_file", "arguments": {"path": "work/../bundle/01-spec.md"}},
        {"name": "read_file", "arguments": {"path": "secrets/k"}},
        {"name": "write_file", "arguments": {"path": "work/big.py", "content": "a" * 524289}},
        {"name": "delete_file", "arguments": {"path": "work/a.py"}},
        {"name": "read_file", "arguments": {"path": "work/a.py"}},
        {"name": "shell", "arguments": {}},
        {"name": "read_file", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
        {"name": "write_file", "arguments": {"path": "work/b.py"}},
    ]
    (loop_dir / "script.json").write_text(json.dumps(script), encoding="utf-8")

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }
    agentic_generator.generate_agentic(
        bundle, "anthropic:claude-sonnet-5", repo_root=repo_root
    )

    results_log = loop_dir / "results.log"
    assert results_log.is_file(), "the loop stand-in never ran"
    records = [
        json.loads(line)
        for line in results_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    results = [(r[2], r[3]) for r in records]
    assert len(results) == 12, results

    assert results[0] == ("wrote work/a.py", False)
    assert results[1] == ("x = 1", False)
    for i in (2, 3, 4):
        text, is_error = results[i]
        assert is_error is True, (i, results[i])
        assert text.startswith("path not allowed:"), (i, results[i])
    text, is_error = results[5]
    assert is_error is True, results[5]
    assert "524288" in text, results[5]
    assert results[6] == ("deleted work/a.py", False)
    assert results[7][1] is True, results[7]
    for i in (8, 9):
        text, is_error = results[i]
        assert is_error is True, (i, results[i])
        assert text.startswith("bad call:"), (i, results[i])
    assert results[10] == ("finished", False)
    assert results[11] == ("already finished", True)