# hotdocs-criterion: sha256:2f2fa382e9137421a19eca5a6a39968d0b88fc86272f8edfd87a669906e2a5e0
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON_HEADER = (
    "import json\n"
    "\n"
    "def _log(fn, **kw):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'fn': fn, 'args': kw}, default=repr) + '\\n')\n"
    "\n"
)


def _gen_result(files, model_call_error):
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "m",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": files,
        "model_call_error": model_call_error,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


VERIFY_REPORT = {
    "component_id": "comp-widget",
    "criteria": [
        {
            "id": "AC-W-001",
            "covers": "R-W-1",
            "kind": "generated-test",
            "result": "fail",
            "failure_origin": "environment",
            "failure_detail": {"message": "javascript needs node >= 24"},
        },
        {
            "id": "AC-W-002",
            "covers": "R-W-2",
            "kind": "generated-test",
            "result": "fail",
            "failure_origin": "implementation",
        },
    ],
    "requirement_results": {"R-W-1": "fail", "R-W-2": "fail"},
    "interface_drift": False,
    "mutation_score": None,
    "mutation_error": None,
    "mutation_threshold": None,
    "mutation_mutants": None,
    "mutation_killed": None,
    "mutation_survivors": [],
    "assets": [],
    "drivers": [],
    "overall": "fail",
}


def _write(repo_root, slug, module, body, log):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log)) + "\n" + COMMON_HEADER + body
    (d / (module + ".py")).write_text(src, encoding="utf-8")


def _build(repo_root, log, gen_result):
    _write(
        repo_root, "generator", "generator",
        "RESULT = " + repr(gen_result) + "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generate', model=model, retry_feedback=retry_feedback)\n"
        "    return dict(RESULT)\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache')\n"
        "    return None\n",
        log,
    )
    _write(
        repo_root, "agentic-generator", "agentic_generator",
        "GEN_RESULT = " + repr(gen_result) + "\n"
        "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log('generate_agentic')\n"
        "    return dict(GEN_RESULT)\n",
        log,
    )
    _write(
        repo_root, "surface-checker", "surface_checker",
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface', component_id=component_id)\n"
        "    return {'ok': True, 'findings': []}\n",
        log,
    )
    _write(
        repo_root, "verifier-orchestrator", "verifier_orchestrator",
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = " + repr(VERIFY_REPORT) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return json.loads(json.dumps(REPORT))\n",
        log,
    )
    _write(
        repo_root, "test-author", "test_author",
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log('author_test')\n"
        "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-W-001', 'model': model,\n"
        "            'seed': seed, 'prompt_version': 'v1', 'cache_hit': False, 'file': None,\n"
        "            'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "            'repair_attempts': 0, 'probe_findings': []}\n",
        log,
    )
    _write(
        repo_root, "llm-endpoint", "llm_endpoint",
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log('complete')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n",
        log,
    )
    _write(
        repo_root, "llm-vision", "llm_vision",
        "def complete_with_images(prompt, images, model, *, repo_root=None, claude_command='claude', backend=None):\n"
        "    _log('complete_with_images')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n",
        log,
    )


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line)["fn"] for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_environment_verification_failure_stops_loop(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build(repo_root, log, _gen_result({"widget.py": "X = 1"}, None))

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m", max_attempts=3
    )

    calls = _calls(log)
    assert calls.count("generate") == 1
    assert calls.count("verify") == 1
    assert calls.count("commit_cache") == 0

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    attempt = attempts[0]
    assert attempt["outcome"] == "verification_failed"
    assert attempt["failed_requirements"] == ["R-W-2"]
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "environment"


def test_environment_generation_failure_stops_loop(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build(
        repo_root, log,
        _gen_result({}, {"category": "environment", "message": "javascript needs node >= 24"}),
    )

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m", max_attempts=3
    )

    calls = _calls(log)
    assert calls.count("generate") == 1
    assert calls.count("verify") == 0
    assert calls.count("commit_cache") == 0

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert attempts[0]["outcome"] == "generation_failed"
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "environment"