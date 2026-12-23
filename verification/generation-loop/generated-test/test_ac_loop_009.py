# hotdocs-criterion: sha256:46282ba58eb4e3a95d84fd0e3bb4b47b17ac80a77aac48b5257143f1c238c76c
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(log_path, name):\n"
    "    with open(log_path, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name}) + '\\n')\n"
)


def _generation_result(files, model_call_error):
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


def _failing_report():
    return {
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
        "interface_drift_findings": [],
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


def _write(path, source):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def _build_repo(tmp_path, gen_result, report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    log = repr(str(log_path))
    gen = repo_root / "gen"

    _write(
        gen / "generator" / "generator.py",
        LOG_HELPER
        + "LOG = " + log + "\n"
        + "RESULT = " + repr(gen_result) + "\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    _log(LOG, 'generate')\n"
        + "    return RESULT\n"
        + "def commit_cache(result, repo_root=None):\n"
        + "    _log(LOG, 'commit_cache')\n"
        + "    return None\n",
    )
    _write(
        gen / "agentic-generator" / "agentic_generator.py",
        LOG_HELPER
        + "LOG = " + log + "\n"
        + "RESULT = " + repr(gen_result) + "\n"
        + "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        + "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        + "                     wall_seconds=1800.0, claude_command='claude'):\n"
        + "    _log(LOG, 'generate_agentic')\n"
        + "    return RESULT\n",
    )
    _write(
        gen / "surface-checker" / "surface_checker.py",
        LOG_HELPER
        + "LOG = " + log + "\n"
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + "    _log(LOG, 'check_surface')\n"
        + "    return {'ok': True, 'findings': []}\n",
    )
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        LOG_HELPER
        + "LOG = " + log + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "REPORT = " + repr(report) + "\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log(LOG, 'verify')\n"
        + "    return REPORT\n",
    )
    _write(
        gen / "test-author" / "test_author.py",
        LOG_HELPER
        + "LOG = " + log + "\n"
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        + "    _log(LOG, 'author_test')\n"
        + "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-W-001', 'model': model,\n"
        + "            'seed': seed, 'prompt_version': 'v1', 'cache_hit': False, 'file': None,\n"
        + "            'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        + "            'repair_attempts': 0, 'probe_findings': []}\n",
    )
    _write(
        gen / "llm-endpoint" / "llm_endpoint.py",
        LOG_HELPER
        + "LOG = " + log + "\n"
        + "def complete(prompt, model, *, backend=None, **params):\n"
        + "    _log(LOG, 'complete')\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n",
    )
    _write(
        gen / "llm-vision" / "llm_vision.py",
        LOG_HELPER
        + "LOG = " + log + "\n"
        + "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        + "                         claude_command='claude', backend=None):\n"
        + "    _log(LOG, 'complete_with_images')\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n",
    )
    return repo_root, log_path


def _calls(log_path):
    lines = [l for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [json.loads(l)["call"] for l in lines]


def test_environment_criterion_failure_stops_loop(tmp_path):
    gen_result = _generation_result({"widget.py": "X = 1"}, None)
    repo_root, log_path = _build_repo(tmp_path, gen_result, _failing_report())
    bundle = {"component_id": "comp-widget"}

    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )

    calls = _calls(log_path)
    assert calls.count("generate") == 1
    assert calls.count("verify") == 1
    assert "commit_cache" not in calls

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    attempt = attempts[0]
    assert field(attempt, "outcome") == "verification_failed"
    assert field(attempt, "failed_requirements") == ["R-W-2"]
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "environment"


def test_environment_generation_error_stops_loop(tmp_path):
    gen_result = _generation_result(
        {}, {"category": "environment", "message": "javascript needs node >= 24"}
    )
    repo_root, log_path = _build_repo(tmp_path, gen_result, _failing_report())
    bundle = {"component_id": "comp-widget"}

    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )

    calls = _calls(log_path)
    assert calls.count("generate") == 1
    assert calls.count("verify") == 0

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "generation_failed"
    assert field(result, "stop_reason") == "environment"