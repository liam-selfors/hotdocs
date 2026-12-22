# hotdocs-criterion: sha256:48ee11431f37858c5ccf75cbed584956c847a837d110887d707725e2f79b1625
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _generator_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _calls():\n"
        "    try:\n"
        "        with open(LOG, 'r', encoding='utf-8') as fh:\n"
        "            return [json.loads(line) for line in fh if line.strip()]\n"
        "    except FileNotFoundError:\n"
        "        return []\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def _result(files, error, retry_feedback):\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': 'm',\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': files,\n"
        "        'model_call_error': error,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    n = len([c for c in _calls() if c.get('call') == 'generate'])\n"
        "    _log({'call': 'generate', 'model': model, 'retry_feedback': retry_feedback})\n"
        "    if n == 0:\n"
        "        return _result({}, {'category': 'missing_asset', 'message': 'asset missing'}, retry_feedback)\n"
        "    if n == 1:\n"
        "        return _result({}, {'category': 'malformed_layout', 'message': 'bad layout'}, retry_feedback)\n"
        "    return _result({'widget.py': 'X = 1'}, None, retry_feedback)\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'call': 'commit_cache'})\n"
        "    return None\n"
        "\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n"
    )


def _agentic_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "AGENT_PROMPT_VERSION = 'agent-v2'\n"
        "CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
        "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'generate_agentic'}) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget', 'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model, 'prompt_version': 'agent-v2', 'cache_hit': False,\n"
        "        'files': {}, 'model_call_error': {'category': 'network', 'message': 'unexpected'},\n"
        "        'refused': None, 'retry_feedback': retry_feedback, 'mode': 'agentic',\n"
        "        'transcript_sha256': None, 'turns': 0, 'tool_calls': 0, 'isolation': None,\n"
        "    }\n"
    )


def _surface_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'check_surface', 'component_id': component_id}) + '\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )


def _verifier_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'verify', 'component_id': component_id}) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [\n"
        "            {'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001', 'kind': 'compiled', 'result': 'pass'},\n"
        "        ],\n"
        "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 0.95,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 20,\n"
        "        'mutation_killed': 19,\n"
        "        'mutation_survivors': ['widget.py:1: 1 -> 2'],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n"
    )


def _test_author_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'author_test'}) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget', 'criterion_id': 'AC-WIDGET-001', 'model': model,\n"
        "        'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py', 'content': ''},\n"
        "        'model_call_error': None, 'repair_attempts': 0, 'probe_findings': [],\n"
        "    }\n"
    )


def _llm_endpoint_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'complete'}) + '\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n"
    )


def _llm_vision_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None, claude_command='claude', backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': 'complete_with_images'}) + '\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )


def _read_log(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_loop_008(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log_path = log_dir / "calls.jsonl"

    gen = repo_root / "gen"
    _write(gen / "generator" / "generator.py", _generator_source(log_path))
    _write(gen / "agentic-generator" / "agentic_generator.py", _agentic_source(log_path))
    _write(gen / "surface-checker" / "surface_checker.py", _surface_source(log_path))
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", _verifier_source(log_path))
    _write(gen / "test-author" / "test_author.py", _test_author_source(log_path))
    _write(gen / "llm-endpoint" / "llm_endpoint.py", _llm_endpoint_source(log_path))
    _write(gen / "llm-vision" / "llm_vision.py", _llm_vision_source(log_path))

    bundle = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64}

    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )

    calls = _read_log(log_path)
    generate_calls = [c for c in calls if c.get("call") == "generate"]
    assert len(generate_calls) == 3

    attempts = field(result, "attempts")
    assert len(attempts) == 3
    assert [a["outcome"] for a in attempts] == [
        "generation_failed",
        "generation_failed",
        "passed",
    ]
    assert [a["error_category"] for a in attempts] == [
        "missing_asset",
        "malformed_layout",
        None,
    ]
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"