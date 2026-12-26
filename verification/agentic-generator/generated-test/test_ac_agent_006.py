# hotdocs-criterion: sha256:baa844ff0e12b68e7ba4f93d167dcbce3807d58934fc8dbb168b480407c30263
import json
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
    "LOG_DIR = Path(__LOG_DIR__)\n"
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
    "def check_write_allowed(bundle, repo_root=None):\n"
    "    return None\n"
    "\n"
    "\n"
    "def render_prompt_sections(bundle, retry_feedback=None):\n"
    "    return [('Spec', 'SPEC TEXT'), ('Component interface', 'IFACE TEXT')]\n"
    "\n"
    "\n"
    "def write_files(component_id, files, repo_root=None):\n"
    "    with open(LOG_DIR / 'write_files.log', 'a') as fh:\n"
    "        fh.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
    "\n"
    "\n"
    "def check_assets(component_id, files, repo_root=None):\n"
    "    with open(LOG_DIR / 'check_assets.log', 'a') as fh:\n"
    "        fh.write(json.dumps([component_id, files, str(repo_root)]) + '\\n')\n"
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
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "LOG_DIR = Path(__LOG_DIR__)\n"
    "SCRIPT = Path(__SCRIPT__)\n"
    "STOP = __STOP__\n"
    "MODEL_CALL_ERROR = __MCE__\n"
    "\n"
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
    "        return dict(text=self.text, transcript=self.transcript, turns=self.turns,\n"
    "                    tool_calls=self.tool_calls, stop=self.stop,\n"
    "                    model_call_error=self.model_call_error)\n"
    "\n"
    "\n"
    "def run_tool_loop(system, prompt, model, tools, execute, *, max_turns=40,\n"
    "                  max_tool_calls=120, wall_seconds=1800.0, repo_root=None,\n"
    "                  claude_command='claude'):\n"
    "    with open(LOG_DIR / 'loop_args.log', 'a') as fh:\n"
    "        fh.write(json.dumps([system, prompt, model, [t.get('name') for t in tools],\n"
    "                             max_turns, max_tool_calls, wall_seconds,\n"
    "                             str(repo_root), claude_command]) + '\\n')\n"
    "    steps = json.loads(SCRIPT.read_text())\n"
    "    calls = 0\n"
    "    for step in steps:\n"
    "        name = step[0]\n"
    "        arguments = step[1]\n"
    "        calls += 1\n"
    "        text, is_error = execute(name, arguments)\n"
    "        with open(LOG_DIR / 'loop_calls.log', 'a') as fh:\n"
    "            fh.write(json.dumps([name, arguments, text, is_error]) + '\\n')\n"
    "    return ToolLoopResult('stopped', [], 2, calls, STOP, MODEL_CALL_ERROR)\n"
)


def _write_stand_ins(repo_root, log_dir, stop, model_call_error):
    gen_dir = repo_root / "gen" / "generator"
    gen_dir.mkdir(parents=True)
    (gen_dir / "generator.py").write_text(
        GENERATOR_SOURCE.replace("__LOG_DIR__", repr(str(log_dir)))
    )

    script = log_dir / "script.json"
    script.write_text(
        json.dumps([["write_file", {"path": "work/widget.py", "content": "X = 1\n"}]])
    )

    loop_dir = repo_root / "gen" / "llm-tool-endpoint"
    loop_dir.mkdir(parents=True)
    source = (
        LOOP_SOURCE.replace("__LOG_DIR__", repr(str(log_dir)))
        .replace("__SCRIPT__", repr(str(script)))
        .replace("__STOP__", repr(stop))
        .replace("__MCE__", repr(model_call_error))
    )
    (loop_dir / "llm_tool_endpoint.py").write_text(source)


@pytest.mark.parametrize(
    "stop, category",
    [
        ("budget_exhausted", "agent_budget_exhausted"),
        ("end_turn", "agent_unfinished"),
        ("error", "rate_limit"),
    ],
)
def test_ac_agent_006_unfinished_loop_writes_nothing(tmp_path, monkeypatch, stop, category):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()

    loop_error = {"category": "rate_limit", "message": "m"} if stop == "error" else None
    _write_stand_ins(repo_root, log_dir, stop, loop_error)

    monkeypatch.setattr(agentic_generator, "CONTAINER_ENGINES", ("/nonexistent/engine",))

    bundle = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "hint_code": None,
    }

    result = agentic_generator.generate_agentic(
        bundle, "anthropic:claude-sonnet-5", None, repo_root=repo_root
    )

    # The loop stand-in ran and the script's write_file call reached execute.
    calls_log = log_dir / "loop_calls.log"
    assert calls_log.is_file(), "loop stand-in never called execute"
    recorded = [json.loads(line) for line in calls_log.read_text().splitlines() if line.strip()]
    assert len(recorded) == 1
    assert recorded[0][0] == "write_file"
    assert recorded[0][1] == {"path": "work/widget.py", "content": "X = 1\n"}

    # Then: files is empty.
    assert field(result, "files") == {}

    # Then: write_files was never called.
    write_log = log_dir / "write_files.log"
    assert (not write_log.exists()) or write_log.read_text().strip() == ""

    # Then: model_call_error's category is <category>.
    error = field(result, "model_call_error")
    assert error is not None
    assert field(error, "category") == category
    message = field(error, "message")
    assert isinstance(message, str) and message != ""
    if stop == "error":
        assert error == {"category": "rate_limit", "message": "m"}