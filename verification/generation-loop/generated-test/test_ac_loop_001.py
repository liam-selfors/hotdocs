# hotdocs-criterion: sha256:7ea55b77ba8ca987b39aea7b2dcd0472c6306401a60ea39713294a201e16f9e8
import pytest
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPERS = (
    "def _log(name):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(name + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    try:\n"
    "        with open(LOG, encoding='utf-8') as fh:\n"
    "            return sum(1 for line in fh if line.strip() == name)\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "\n"
)


GENERATOR_BODY = (
    "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
    "    index = _count('generate')\n"
    "    _log('generate')\n"
    "    kind, value = SCRIPT[min(index, len(SCRIPT) - 1)]\n"
    "    err = None\n"
    "    refused = None\n"
    "    if kind == 'error':\n"
    "        err = {'category': value, 'message': 'stand-in ' + value}\n"
    "    else:\n"
    "        refused = value\n"
    "    return {\n"
    "        'component_id': 'comp-widget',\n"
    "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
    "        'model': model,\n"
    "        'prompt_version': 'v12',\n"
    "        'cache_hit': False,\n"
    "        'files': {},\n"
    "        'model_call_error': err,\n"
    "        'refused': refused,\n"
    "        'retry_feedback': list(retry_feedback) if retry_feedback else None,\n"
    "        'mode': 'single',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "\n"
    "def commit_cache(result, repo_root=None):\n"
    "    _log('commit_cache')\n"
    "    return None\n"
)


AGENTIC_BODY = (
    "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
    "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
    "                     wall_seconds=1800.0, claude_command='claude'):\n"
    "    _log('generate_agentic')\n"
    "    return {\n"
    "        'component_id': 'comp-widget',\n"
    "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
    "        'model': model,\n"
    "        'prompt_version': 'agent-v2',\n"
    "        'cache_hit': False,\n"
    "        'files': {},\n"
    "        'model_call_error': {'category': 'rate_limit', 'message': 'stand-in'},\n"
    "        'refused': None,\n"
    "        'retry_feedback': list(retry_feedback) if retry_feedback else None,\n"
    "        'mode': 'agentic',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
)


SURFACE_BODY = (
    "GATE_VERSION = 'surface-checker@1.2.0'\n"
    "\n"
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    _log('check_surface')\n"
    "    return {'ok': True, 'findings': []}\n"
)


VERIFY_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify')\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 0,\n"
    "        'mutation_killed': 0,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
)


TEST_AUTHOR_BODY = (
    "GATE_VERSION = 'generated_test@3.0.0'\n"
    "\n"
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    _log('author_test')\n"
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
    "    }\n"
)


ENDPOINT_BODY = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    _log('complete')\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'stand-in',\n"
    "            'model_call_error': None}\n"
)


VISION_BODY = (
    "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
    "                         claude_command='claude', backend=None):\n"
    "    _log('complete_with_images')\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'injected',\n"
    "            'model_call_error': None}\n"
)


def _write(repo_root, slug, module, source):
    directory = repo_root / "gen" / slug
    directory.mkdir(parents=True, exist_ok=True)
    (directory / (module + ".py")).write_text(source, encoding="utf-8")


def _plant(repo_root, log_path, script):
    prefix = "LOG = " + repr(str(log_path)) + "\n\n" + LOG_HELPERS
    _write(
        repo_root,
        "generator",
        "generator",
        prefix + "SCRIPT = " + repr(script) + "\n\n" + GENERATOR_BODY,
    )
    _write(repo_root, "agentic-generator", "agentic_generator", prefix + AGENTIC_BODY)
    _write(repo_root, "surface-checker", "surface_checker", prefix + SURFACE_BODY)
    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", prefix + VERIFY_BODY)
    _write(repo_root, "test-author", "test_author", prefix + TEST_AUTHOR_BODY)
    _write(repo_root, "llm-endpoint", "llm_endpoint", prefix + ENDPOINT_BODY)
    _write(repo_root, "llm-vision", "llm_vision", prefix + VISION_BODY)


def _calls(log_path):
    if not log_path.exists():
        return []
    return [line.strip() for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _bundle():
    return {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64}


def test_non_retried_error_category_stops_with_not_retried(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant(repo_root, log_path, [("error", "truncated_response"), ("error", "rate_limit")])

    result = generation_loop.run_attempts("comp-widget", _bundle(), repo_root, "m")

    calls = _calls(log_path)
    assert calls.count("generate") == 2
    assert "check_surface" not in calls
    assert "verify" not in calls

    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert [field(a, "outcome") for a in attempts] == ["generation_failed", "generation_failed"]
    assert [field(a, "error_category") for a in attempts] == ["truncated_response", "rate_limit"]
    assert field(result, "stop_reason") == "not_retried"


def test_refused_ends_loop_at_once(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant(repo_root, log_path, [("refused", "sealed-component")])

    result = generation_loop.run_attempts(
        "comp-widget", _bundle(), repo_root, "m", max_attempts=3
    )

    calls = _calls(log_path)
    assert calls.count("generate") == 1
    assert "check_surface" not in calls
    assert "verify" not in calls

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "refused"
    assert field(result, "stop_reason") == "refused"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mode": "turbo"},
        {"max_attempts": 0},
    ],
)
def test_invalid_mode_or_max_attempts_raises_before_any_call(tmp_path, kwargs):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant(repo_root, log_path, [("error", "rate_limit")])

    with pytest.raises(ValueError):
        generation_loop.run_attempts("comp-widget", _bundle(), repo_root, "m", **kwargs)

    assert _calls(log_path) == []