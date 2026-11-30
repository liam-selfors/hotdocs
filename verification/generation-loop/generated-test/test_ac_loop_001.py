# hotdocs-criterion: sha256:413eb3b1380c53a5f251fad976b3ebdd70015bd4b582a959234cc227ca353e01
import json
from pathlib import Path

import pytest

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPERS = (
    "def _log(name):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(name + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    try:\n"
    "        with open(LOG) as f:\n"
    "            return sum(1 for line in f if line.strip() == name)\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "\n"
)


def _gen_result(model_call_error=None, refused=None):
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "m",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {},
        "model_call_error": model_call_error,
        "refused": refused,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _write(repo_root, slug, module, source):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _plant(repo_root, log_path, results):
    header = "LOG = " + repr(str(log_path)) + "\n\n" + LOG_HELPERS

    generator_src = (
        header
        + "RESULTS = " + repr(results) + "\n\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    i = _count('generate')\n"
        + "    _log('generate')\n"
        + "    r = dict(RESULTS[min(i, len(RESULTS) - 1)])\n"
        + "    r['retry_feedback'] = retry_feedback\n"
        + "    return r\n"
        + "\n"
        + "def commit_cache(result, repo_root=None):\n"
        + "    _log('commit_cache')\n"
    )
    _write(repo_root, "generator", "generator", generator_src)

    agentic_src = (
        header
        + "RESULTS = " + repr(results) + "\n\n"
        + "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        + "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        + "                     wall_seconds=1800.0, claude_command='claude'):\n"
        + "    i = _count('generate_agentic')\n"
        + "    _log('generate_agentic')\n"
        + "    r = dict(RESULTS[min(i, len(RESULTS) - 1)])\n"
        + "    r['retry_feedback'] = retry_feedback\n"
        + "    r['mode'] = 'agentic'\n"
        + "    return r\n"
    )
    _write(repo_root, "agentic-generator", "agentic_generator", agentic_src)

    surface_src = (
        header
        + "GATE_VERSION = 'surface-checker@1.2.0'\n\n"
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + "    _log('check_surface')\n"
        + "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root, "surface-checker", "surface_checker", surface_src)

    verify_src = (
        header
        + "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log('verify')\n"
        + "    return {\n"
        + "        'component_id': component_id,\n"
        + "        'criteria': [],\n"
        + "        'requirement_results': {},\n"
        + "        'interface_drift': False,\n"
        + "        'mutation_score': None,\n"
        + "        'mutation_error': None,\n"
        + "        'assets': [],\n"
        + "        'drivers': [],\n"
        + "        'overall': 'pass',\n"
        + "    }\n"
    )
    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", verify_src)

    author_src = (
        header
        + "GATE_VERSION = 'generated_test@3.0.0'\n\n"
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        + "    _log('author_test')\n"
        + "    return {\n"
        + "        'component_id': 'comp-widget',\n"
        + "        'criterion_id': 'AC-WIDGET-001',\n"
        + "        'model': model,\n"
        + "        'seed': seed,\n"
        + "        'prompt_version': 'v1',\n"
        + "        'cache_hit': False,\n"
        + "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py', 'content': 'x = 1\\n'},\n"
        + "        'model_call_error': None,\n"
        + "        'repair_attempts': 0,\n"
        + "        'probe_findings': [],\n"
        + "    }\n"
    )
    _write(repo_root, "test-author", "test_author", author_src)

    endpoint_src = (
        header
        + "DEFAULT_TIMEOUT_SECONDS = 600\n\n"
        + "def complete(prompt, model, *, backend=None, **params):\n"
        + "    _log('complete')\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
    )
    _write(repo_root, "llm-endpoint", "llm_endpoint", endpoint_src)

    vision_src = (
        header
        + "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        + "MAX_IMAGES = 8\n"
        + "MAX_IMAGE_BYTES = 5000000\n\n"
        + "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        + "                         claude_command='claude', backend=None):\n"
        + "    _log('complete_with_images')\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root, "llm-vision", "llm_vision", vision_src)


def _calls(log_path):
    if not log_path.exists():
        return []
    return [line.strip() for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _setup(tmp_path, results):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant(repo_root, log_path, results)
    return repo_root, log_path


BUNDLE = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64, "hint_code": None}


def test_retried_then_not_retried_error(tmp_path):
    results = [
        _gen_result(model_call_error={"category": "truncated_response", "message": "cut off"}),
        _gen_result(model_call_error={"category": "rate_limit", "message": "429"}),
    ]
    repo_root, log_path = _setup(tmp_path, results)

    result = generation_loop.run_attempts("comp-widget", BUNDLE, repo_root, "m")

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
    results = [_gen_result(refused="sealed-component")]
    repo_root, log_path = _setup(tmp_path, results)

    result = generation_loop.run_attempts("comp-widget", BUNDLE, repo_root, "m", max_attempts=3)

    calls = _calls(log_path)
    assert calls.count("generate") == 1

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "refused"
    assert field(result, "stop_reason") == "refused"


@pytest.mark.parametrize("kwargs", [{"mode": "turbo"}, {"max_attempts": 0}])
def test_invalid_arguments_raise_before_any_call(tmp_path, kwargs):
    results = [_gen_result(model_call_error={"category": "rate_limit", "message": "429"})]
    repo_root, log_path = _setup(tmp_path, results)

    with pytest.raises(ValueError):
        generation_loop.run_attempts("comp-widget", BUNDLE, repo_root, "m", **kwargs)

    assert _calls(log_path) == []