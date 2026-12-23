# hotdocs-criterion: sha256:81fe404c1cb6081277ce794636593d34fe361cfeb1ab7a822ac344506b137bc9
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    n = 0\n"
    "    try:\n"
    "        with open(LOG_PATH, encoding='utf-8') as fh:\n"
    "            for line in fh:\n"
    "                line = line.strip()\n"
    "                if line and json.loads(line).get('call') == name:\n"
    "                    n += 1\n"
    "    except FileNotFoundError:\n"
    "        pass\n"
    "    return n\n"
    "\n"
)


def _header(log_path):
    return "LOG_PATH = " + repr(str(log_path)) + "\n" + LOG_HELPER


def _write(repo_root, slug, module, body, log_path):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(_header(log_path) + body, encoding="utf-8")


def _gen_result_source(mode_value):
    return (
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': {" + repr("widget.py") + ": " + repr("X = 1") + "},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': " + repr(mode_value) + ",\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
    )


def _build_repo(repo_root, log_path):
    _write(
        repo_root, "generator", "generator",
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log({'call': 'generate', 'model': model, 'retry_feedback': retry_feedback})\n"
        + _gen_result_source("single")
        + "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'call': 'commit_cache'})\n"
        "    return None\n",
        log_path,
    )
    _write(
        repo_root, "agentic-generator", "agentic_generator",
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log({'call': 'generate_agentic'})\n"
        + _gen_result_source("agentic"),
        log_path,
    )
    _write(
        repo_root, "surface-checker", "surface_checker",
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    previous = _count('check_surface')\n"
        "    _log({'call': 'check_surface', 'component_id': component_id})\n"
        "    if previous == 0:\n"
        "        return {'ok': False, 'findings': [{'kind': 'import_error', 'message': 'widget failed to import'}]}\n"
        "    return {'ok': True, 'findings': []}\n",
        log_path,
    )
    _write(
        repo_root, "verifier-orchestrator", "verifier_orchestrator",
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id,\n"
        "          'judge_callable': callable(judge),\n"
        "          'test_author_callable': callable(test_author)})\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        "                      'kind': 'generated-test', 'result': 'pass'}],\n"
        "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 0.92,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 25,\n"
        "        'mutation_killed': 23,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n",
        log_path,
    )
    _write(
        repo_root, "test-author", "test_author",
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log({'call': 'author_test'})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'criterion_id': 'AC-WIDGET-001',\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py',\n"
        "                 'content': 'def test_x():\\n    pass\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n",
        log_path,
    )
    _write(
        repo_root, "llm-endpoint", "llm_endpoint",
        "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'call': 'complete'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n",
        log_path,
    )
    _write(
        repo_root, "llm-vision", "llm_vision",
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log({'call': 'complete_with_images'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n",
        log_path,
    )


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_loop_002_surface_failure_then_pass(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path)

    bundle = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64}
    result = generation_loop.run_attempts("comp-widget", bundle, repo_root, "m")

    attempts = field(result, "attempts")
    assert len(attempts) == 2

    first, second = attempts[0], attempts[1]
    assert field(first, "outcome") == "surface_failed"
    assert field(first, "surface_ok") is False
    assert field(first, "overall") is None

    assert field(second, "outcome") == "passed"
    assert field(second, "surface_ok") is True
    assert field(second, "overall") == "pass"

    calls = _read_log(log_path)
    surface_calls = [c for c in calls if c["call"] == "check_surface"]
    assert len(surface_calls) == 2

    verify_calls = [c for c in calls if c["call"] == "verify"]
    assert len(verify_calls) == 1
    assert verify_calls[0]["component_id"] == "comp-widget"
    assert verify_calls[0]["judge_callable"] is True
    assert verify_calls[0]["test_author_callable"] is True