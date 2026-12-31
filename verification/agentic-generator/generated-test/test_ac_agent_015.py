# hotdocs-criterion: sha256:075c6fbd6b306563eb2c9f6e6a3756f5f546eb500b4c7f47a66f0b19b2344522
import json
import os
import stat
import sys
from pathlib import Path

import agentic_generator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_generator_stand_in(repo_root):
    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True, exist_ok=True)
    write_log = str(repo_root / "write_files.log")
    assets_log = str(repo_root / "check_assets.log")
    no_env = str(repo_root / "NO_ENV")
    source = (
        "import json\n"
        "import os\n"
        "from dataclasses import dataclass, field\n"
        "\n"
        "WRITE_LOG = " + repr(write_log) + "\n"
        "ASSETS_LOG = " + repr(assets_log) + "\n"
        "NO_ENV = " + repr(no_env) + "\n"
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
        "    with open(WRITE_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    with open(ASSETS_LOG, 'a') as f:\n"
        "        f.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
        "    for content in files.values():\n"
        "        if 'bad' in content:\n"
        "            return ('malformed_layout', ['static/app.txt: bad'])\n"
        "    return (None, [])\n"
        "\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    if os.path.exists(NO_ENV):\n"
        "        return ('environment', ['fake needs fakeprog >= 2'])\n"
        "    return (None, [])\n"
    )
    (gen_dir / "generator.py").write_text(source)


def _write_loop_stand_in(repo_root, script_path, calls_log, results_log):
    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "import json\n"
        "from dataclasses import dataclass, field, asdict\n"
        "\n"
        "SCRIPT = " + repr(str(script_path)) + "\n"
        "CALLS_LOG = " + repr(str(calls_log)) + "\n"
        "RESULTS_LOG = " + repr(str(results_log)) + "\n"
        "\n"
        "\n"
        "@dataclass\n"
        "class ToolLoopResult:\n"
        "    text: str = ''\n"
        "    transcript: list = field(default_factory=list)\n"
        "    turns: int = 0\n"
        "    tool_calls: int = 0\n"
        "    stop: str = 'end_turn'\n"
        "    model_call_error: object = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return asdict(self)\n"
        "\n"
        "\n"
        "class ToolUseUnsupported(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
        "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
        "                  claude_command='claude'):\n"
        "    with open(CALLS_LOG, 'a') as f:\n"
        "        f.write(json.dumps({'system': system, 'prompt': prompt, 'model': model,\n"
        "                            'tools': tools, 'max_turns': max_turns,\n"
        "                            'max_tool_calls': max_tool_calls,\n"
        "                            'wall_seconds': wall_seconds,\n"
        "                            'repo_root': str(repo_root),\n"
        "                            'claude_command': claude_command}, default=str) + '\\n')\n"
        "    with open(SCRIPT) as f:\n"
        "        steps = json.load(f)\n"
        "    count = 0\n"
        "    for step in steps:\n"
        "        text, is_error = execute(step['name'], step['arguments'])\n"
        "        count += 1\n"
        "        with open(RESULTS_LOG, 'a') as f:\n"
        "            f.write(json.dumps([step['name'], step['arguments'], text, bool(is_error)]) + '\\n')\n"
        "    return ToolLoopResult(text='done', transcript=[], turns=1, tool_calls=count,\n"
        "                          stop='end_turn', model_call_error=None)\n"
    )
    (loop_dir / "llm_tool_endpoint.py").write_text(source)


def _write_sandbox_exec(bin_dir):
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = (
        "#!/bin/sh\n"
        "LOG=\"$(dirname \"$0\")/sandbox-exec.log\"\n"
        "printf 'cwd=%s\\t%s\\n' \"$(pwd -P)\" \"$*\" >> \"$LOG\"\n"
        "for last; do :; done\n"
        "if [ \"$last\" = \"/usr/bin/true\" ]; then\n"
        "  exit 0\n"
        "fi\n"
        "shift 2\n"
        "exec \"$@\"\n"
    )
    path = bin_dir / "sandbox-exec"
    path.write_text(script)
    path.chmod(0o755)
    return path


def _setup(tmp_path, content):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    script_path = tmp_path / "script.json"
    calls_log = tmp_path / "loop_calls.log"
    results_log = tmp_path / "loop_results.log"
    steps = [
        {"name": "write_file", "arguments": {"path": "work/widget.py", "content": content}},
        {"name": "check_import", "arguments": {}},
        {"name": "finish", "arguments": {"summary": "done"}},
    ]
    script_path.write_text(json.dumps(steps))
    _write_generator_stand_in(repo_root)
    _write_loop_stand_in(repo_root, script_path, calls_log, results_log)
    return repo_root, results_log


def _bundle():
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "hint_code": None,
    }


def _records(results_log):
    assert results_log.exists(), "loop stand-in recorded no tool results"
    return [json.loads(line) for line in results_log.read_text().splitlines() if line.strip()]


def _check_import_record(records):
    found = [r for r in records if r[0] == "check_import"]
    assert len(found) == 1, records
    return found[0]


def test_check_import_runs_under_containment_prefix(tmp_path, monkeypatch):
    repo_root, results_log = _setup(tmp_path, "A = 1\n")
    bin_dir = tmp_path / "bin"
    _write_sandbox_exec(bin_dir)

    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    agentic_generator.generate_agentic(
        _bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    record = _check_import_record(_records(results_log))
    assert record[2] == "0\n", record
    assert record[3] is False, record

    log_path = bin_dir / "sandbox-exec.log"
    assert log_path.exists(), "sandbox-exec stand-in was never started"
    lines = [line for line in log_path.read_text().splitlines() if line.strip()]
    non_probe = [line for line in lines if not line.rstrip().endswith("/usr/bin/true")]
    assert len(non_probe) == 1, lines
    assert "import widget" in non_probe[0], non_probe[0]


def test_check_import_refused_when_not_contained_and_unsafe_signal(tmp_path, monkeypatch):
    content = "import os\n" + "def stop():\n" + "    os.kill(-1, 9)\n"
    repo_root, results_log = _setup(tmp_path, content)
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()

    monkeypatch.setenv(
        "PATH", str(empty_dir) + os.pathsep + os.path.dirname(sys.executable)
    )
    monkeypatch.delenv("HOTDOCS_CONTAINED", raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    agentic_generator.generate_agentic(
        _bundle(), "m", repo_root=repo_root, allow_unisolated_exec=True
    )

    record = _check_import_record(_records(results_log))
    text, is_error = record[2], record[3]
    assert is_error is True, record
    assert text.startswith("not run while test runs are not contained: "), text
    assert "signals PID -1" in text, text