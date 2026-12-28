# hotdocs-criterion: sha256:f8d3e1da089a3caf07a173976426df092000aaef3b0235a7ed36312a1362b865
import json
import os
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_loop_stand_in(repo_root, script_path, calls_log, args_log):
    target = repo_root / "gen" / "llm-tool-endpoint" / "llm_tool_endpoint.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "CALLS = " + repr(str(calls_log)) + "\n"
        "ARGS = " + repr(str(args_log)) + "\n"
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
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(ARGS, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                            'tools': [t['name'] for t in tools],\n"
        "                            'max_turns': max_turns, 'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds,\n"
        "                            'repo_root': None if repo_root is None else str(repo_root),\n"
        "                            'claude_command': claude_command}) + '\\n')\n"
        "    with open(SCRIPT, encoding='utf-8') as f:\n"
        "        steps = json.load(f)\n"
        "    transcript = []\n"
        "    count = 0\n"
        "    for name, arguments in steps:\n"
        "        text, is_error = execute(name, arguments)\n"
        "        count += 1\n"
        "        transcript.append({'role': 'user', 'content': text})\n"
        "        with open(CALLS, 'a', encoding='utf-8') as f:\n"
        "            f.write(json.dumps([name, arguments, text, bool(is_error)]) + '\\n')\n"
        "    return ToolLoopResult('done', transcript, len(steps) + 1, count, 'end_turn', None)\n"
    )
    target.write_text(src, encoding="utf-8")


def _write_generator_stand_in(repo_root, log_dir):
    target = repo_root / "gen" / "generator" / "generator.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "import json\n"
        "from dataclasses import dataclass, field\n"
        "from pathlib import Path\n"
        "LOG_DIR = " + repr(str(log_dir)) + "\n"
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
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    with open(Path(LOG_DIR) / 'write_files.log', 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps([component_id, files, None if repo_root is None else str(repo_root)]) + '\\n')\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(Path(LOG_DIR) / 'check_assets.log', 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps([component_id, files, None if repo_root is None else str(repo_root)]) + '\\n')\n"
        "    for content in files.values():\n"
        "        if 'bad' in content:\n"
        "            return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if repo_root is not None and (Path(repo_root) / 'NO_ENV').exists():\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    target.write_text(src, encoding="utf-8")


def _setup(tmp_path, steps):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    script_path = logs / "script.json"
    script_path.write_text(json.dumps(steps), encoding="utf-8")
    calls_log = logs / "calls.log"
    args_log = logs / "args.log"
    _write_loop_stand_in(repo_root, script_path, calls_log, args_log)
    _write_generator_stand_in(repo_root, logs)
    return repo_root, calls_log


def _bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "spec": "SPEC TEXT",
        "interface": "IFACE TEXT",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {},
    }


def _read_calls(calls_log):
    if not calls_log.exists():
        return []
    return [json.loads(line) for line in calls_log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _check_import_record(calls_log, result):
    records = [r for r in _read_calls(calls_log) if r[0] == "check_import"]
    assert len(records) == 1, (
        "expected one check_import call, got " + repr(_read_calls(calls_log))
        + "; result: " + repr(result)
    )
    return records[0][2], records[0][3]


def _make_stand_in_sandbox_exec(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "sandbox-exec"
    src = (
        "#!/bin/sh\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> \"$(dirname \"$0\")/sandbox-exec.log\"\n"
        "eval last=\\${$#}\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
        "  exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    script.write_text(src, encoding="utf-8")
    script.chmod(0o755)
    return bin_dir


def test_check_import_runs_under_containment_prefix(tmp_path, monkeypatch):
    steps = [
        ["write_file", {"path": "work/widget.py", "content": "A = 1\n"}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    repo_root, calls_log = _setup(tmp_path, steps)
    bin_dir = _make_stand_in_sandbox_exec(tmp_path)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    result = agentic_generator.generate_agentic(
        _bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    text, is_error = _check_import_record(calls_log, result)
    assert (text, is_error) == ("0\n", False), "result: " + repr(result)

    log = bin_dir / "sandbox-exec.log"
    assert log.exists(), "sandbox-exec was never started"
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
    non_probe = [line for line in lines if not line.rstrip().endswith("/usr/bin/true")]
    assert len(non_probe) == 1, repr(lines)
    assert "import widget" in non_probe[0], repr(non_probe[0])


def test_check_import_refused_when_not_contained_and_unsafe_signal(tmp_path, monkeypatch):
    content = "import os\n" + "def stop():\n" + "    os.kill(-1, 9)\n"
    steps = [
        ["write_file", {"path": "work/widget.py", "content": content}],
        ["check_import", {}],
        ["finish", {"summary": "done"}],
    ]
    repo_root, calls_log = _setup(tmp_path, steps)
    empty = tmp_path / "empty"
    empty.mkdir()

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))
    monkeypatch.setenv(
        "PATH", str(empty) + os.pathsep + str(Path(sys.executable).parent)
    )
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")

    result = agentic_generator.generate_agentic(
        _bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    text, is_error = _check_import_record(calls_log, result)
    assert is_error is True, repr(text)
    assert text.startswith("not run while test runs are not contained: "), repr(text)
    assert "signals PID -1" in text, repr(text)