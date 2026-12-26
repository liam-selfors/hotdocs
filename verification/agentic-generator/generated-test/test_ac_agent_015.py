# hotdocs-criterion: sha256:45b34266804910fbe541f4dcd465f125e1ed7806bd8f289aa8db9a5871867f7d
import json
import os
import shlex
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_generator_stand_in(repo_root):
    base = repo_root / "gen" / "generator"
    base.mkdir(parents=True, exist_ok=True)
    write_log = repo_root / "write_files.log"
    assets_log = repo_root / "check_assets.log"
    no_env = repo_root / "NO_ENV"
    lines = [
        "import json",
        "import os",
        "from dataclasses import dataclass, field",
        "",
        "WRITE_LOG = " + repr(str(write_log)),
        "ASSETS_LOG = " + repr(str(assets_log)),
        "NO_ENV = " + repr(str(no_env)),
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
        "def check_write_allowed(bundle, repo_root=None):",
        "    return None",
        "",
        "def render_prompt_sections(bundle, retry_feedback=None):",
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]",
        "",
        "def write_files(component_id, files, repo_root=None):",
        "    with open(WRITE_LOG, 'a') as f:",
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')",
        "",
        "def check_assets(component_id, files, repo_root=None):",
        "    with open(ASSETS_LOG, 'a') as f:",
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')",
        "    for content in files.values():",
        "        if 'bad' in content:",
        "            return ('malformed_layout', ['static/app.txt: bad'])",
        "    return (None, [])",
        "",
        "def check_asset_environment(component_id, repo_root=None):",
        "    if repo_root is not None and os.path.exists(os.path.join(str(repo_root), 'NO_ENV')):",
        "        return ('environment', ['fake needs fakeprog >= 2'])",
        "    return (None, [])",
        "",
    ]
    (base / "generator.py").write_text("\n".join(lines))


def write_loop_stand_in(repo_root, script_path, calls_path, results_path):
    base = repo_root / "gen" / "llm-tool-endpoint"
    base.mkdir(parents=True, exist_ok=True)
    lines = [
        "import json",
        "from dataclasses import dataclass",
        "",
        "SCRIPT = " + repr(str(script_path)),
        "CALLS = " + repr(str(calls_path)),
        "RESULTS = " + repr(str(results_path)),
        "",
        "@dataclass",
        "class ToolLoopResult:",
        "    text: str",
        "    transcript: list",
        "    turns: int",
        "    tool_calls: int",
        "    stop: str",
        "    model_call_error: object = None",
        "",
        "    def to_dict(self):",
        "        return {'text': self.text, 'transcript': self.transcript, 'turns': self.turns,",
        "                'tool_calls': self.tool_calls, 'stop': self.stop,",
        "                'model_call_error': self.model_call_error}",
        "",
        "class ToolUseUnsupported(Exception):",
        "    pass",
        "",
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,",
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,",
        "                  claude_command='claude'):",
        "    with open(CALLS, 'a') as f:",
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,",
        "                            'tools': tools, 'max_turns': max_turns,",
        "                            'max_tool_calls': max_tool_calls,",
        "                            'wall_seconds': wall_seconds, 'repo_root': str(repo_root),",
        "                            'claude_command': claude_command}, default=str) + '\\n')",
        "    with open(SCRIPT) as f:",
        "        steps = json.load(f)",
        "    count = 0",
        "    for step in steps:",
        "        name = step[0]",
        "        arguments = step[1]",
        "        text, is_error = execute(name, arguments)",
        "        count += 1",
        "        with open(RESULTS, 'a') as f:",
        "            f.write(json.dumps([name, arguments, text, bool(is_error)]) + '\\n')",
        "    return ToolLoopResult(text='done', transcript=[], turns=1, tool_calls=count,",
        "                          stop='end_turn', model_call_error=None)",
        "",
    ]
    (base / "llm_tool_endpoint.py").write_text("\n".join(lines))


def setup_repo(tmp_path, content):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    script_path = tmp_path / "script.json"
    calls_path = tmp_path / "loop_calls.log"
    results_path = tmp_path / "results.jsonl"
    steps = [
        ["write_file", {"path": "work/widget.py", "content": content}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    script_path.write_text(json.dumps(steps))
    write_generator_stand_in(repo_root)
    write_loop_stand_in(repo_root, script_path, calls_path, results_path)
    return repo_root, results_path


def make_bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }


def check_import_pairs(results_path):
    assert results_path.exists(), "loop stand-in recorded no tool results"
    pairs = []
    for line in results_path.read_text().splitlines():
        if not line.strip():
            continue
        name, arguments, text, is_error = json.loads(line)
        if name == "check_import":
            pairs.append((text, is_error))
    return pairs


def make_sandbox_exec(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = bin_dir / "sandbox-exec.log"
    script = (
        "#!/bin/sh\n"
        "for last in \"$@\"; do :; done\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> " + shlex.quote(str(log)) + "\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then exit 0; fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    tool = bin_dir / "sandbox-exec"
    tool.write_text(script)
    tool.chmod(0o755)
    return bin_dir, log


def test_contained_check_import_runs_under_sandbox_exec(tmp_path, monkeypatch):
    repo_root, results_path = setup_repo(tmp_path, "A = 1")
    bin_dir, log = make_sandbox_exec(tmp_path)

    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    agentic_generator.generate_agentic(
        make_bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    pairs = check_import_pairs(results_path)
    assert len(pairs) == 1, pairs
    assert pairs[0] == ("0\n", False), pairs[0]

    assert log.exists(), "sandbox-exec was never started"
    lines = [line for line in log.read_text().splitlines() if line.strip()]
    non_probe = [line for line in lines if not line.rstrip().endswith("/usr/bin/true")]
    assert len(non_probe) == 1, lines
    assert "import widget" in non_probe[0], non_probe[0]


def test_not_contained_check_import_refuses_unsafe_signals(tmp_path, monkeypatch):
    content = "import os\ndef stop():\n    os.kill(-1, 9)\n"
    repo_root, results_path = setup_repo(tmp_path, content)
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()

    monkeypatch.setenv(
        "PATH", str(empty_dir) + os.pathsep + str(Path(sys.executable).parent)
    )
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    agentic_generator.generate_agentic(
        make_bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    pairs = check_import_pairs(results_path)
    assert len(pairs) == 1, pairs
    text, is_error = pairs[0]
    assert is_error is True, pairs[0]
    assert text.startswith("not run while test runs are not contained: "), text
    assert "signals PID -1" in text, text