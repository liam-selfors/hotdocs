# hotdocs-criterion: sha256:d3733c7e7334722dc13735482dca9de81763944cde466547474362828f8ed110
import json
from pathlib import Path

import pytest

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


_COMMON = (
    "import json\n"
    "\n"
    "def _log(name, args):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps([name, repr(args)]) + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    try:\n"
    "        with open(LOG, encoding='utf-8') as fh:\n"
    "            lines = [l for l in fh.read().splitlines() if l.strip()]\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "    return sum(1 for l in lines if json.loads(l)[0] == name)\n"
    "\n"
)


def _write(repo_root, slug, module, body, log_path):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log_path)) + "\n" + _COMMON + body
    (d / (module + ".py")).write_text(src, encoding="utf-8")


def _plant(repo_root, log_path, gen_results):
    _write(
        repo_root, "generator", "generator",
        "RESULTS = " + repr(gen_results) + "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    n = _count('generate')\n"
        "    _log('generate', [model, retry_feedback])\n"
        "    return dict(RESULTS[min(n, len(RESULTS) - 1)])\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache', [])\n"
        "    return None\n",
        log_path,
    )
    _write(
        repo_root, "agentic-generator", "agentic_generator",
        "RESULTS = " + repr(gen_results) + "\n"
        "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    n = _count('generate_agentic')\n"
        "    _log('generate_agentic', [model, retry_feedback])\n"
        "    return dict(RESULTS[min(n, len(RESULTS) - 1)])\n",
        log_path,
    )
    _write(
        repo_root, "surface-checker", "surface_checker",
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface', [component_id])\n"
        "    return {'ok': True, 'findings': []}\n",
        log_path,
    )
    _write(
        repo_root, "verifier-orchestrator", "verifier_orchestrator",
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', [component_id])\n"
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},\n"
        "            'interface_drift': False, 'interface_drift_findings': [],\n"
        "            'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,\n"
        "            'mutation_mutants': 0, 'mutation_killed': 0, 'mutation_survivors': [],\n"
        "            'assets': [], 'drivers': [], 'overall': 'pass'}\n",
        log_path,
    )
    _write(
        repo_root, "test-author", "test_author",
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log('author_test', [model, seed])\n"
        "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-X-001', 'model': model,\n"
        "            'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "            'file': None, 'model_call_error': {'category': 'network', 'message': 'x'},\n"
        "            'repair_attempts': 0, 'probe_findings': []}\n",
        log_path,
    )
    _write(
        repo_root, "llm-endpoint", "llm_endpoint",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log('complete', [model])\n"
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
        "    _log('complete_with_images', [model])\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n",
        log_path,
    )


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(l)[0] for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _bundle():
    return {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64,
            "hint_code": None}


def test_generation_failed_retried_then_not_retried(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant(repo_root, log_path, [
        _gen_result(model_call_error={"category": "truncated_response", "message": "cut"}),
        _gen_result(model_call_error={"category": "rate_limit", "message": "429"}),
    ])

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
    _plant(repo_root, log_path, [_gen_result(refused="sealed-component")])

    result = generation_loop.run_attempts("comp-widget", _bundle(), repo_root, "m",
                                          max_attempts=3)

    calls = _calls(log_path)
    assert calls.count("generate") == 1
    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "refused"
    assert field(result, "stop_reason") == "refused"


@pytest.mark.parametrize("kwargs", [{"mode": "turbo"}, {"max_attempts": 0}])
def test_invalid_arguments_raise_before_any_call(tmp_path, kwargs):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant(repo_root, log_path, [_gen_result(refused="sealed-component")])

    with pytest.raises(ValueError):
        generation_loop.run_attempts("comp-widget", _bundle(), repo_root, "m", **kwargs)

    assert _calls(log_path) == []