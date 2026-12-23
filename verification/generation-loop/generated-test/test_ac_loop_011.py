# hotdocs-criterion: sha256:04da055ff5a75ebb2f800dd1d545e9b0ee35281a5796c91123460b8e05bcbfbf
import json
from pathlib import Path

import pytest

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _logger_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(name + '\\n')\n"
    )


def _build_repo(repo_root, log_path, report):
    generation_result = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "m",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"widget.py": "X = 1"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    gen = repo_root / "gen"
    logger = _logger_source(log_path)

    _write(
        gen / "generator" / "generator.py",
        logger
        + "RESULT = " + repr(generation_result) + "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generate')\n"
        "    result = dict(RESULT)\n"
        "    result['files'] = dict(RESULT['files'])\n"
        "    result['retry_feedback'] = retry_feedback\n"
        "    return result\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache')\n"
        "    return None\n",
    )

    _write(
        gen / "agentic-generator" / "agentic_generator.py",
        logger
        + "RESULT = " + repr(generation_result) + "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log('generate_agentic')\n"
        "    return dict(RESULT)\n",
    )

    _write(
        gen / "surface-checker" / "surface_checker.py",
        logger
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface')\n"
        "    return {'ok': True, 'findings': []}\n",
    )

    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        logger
        + "REPORT = " + repr(report) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    report = dict(REPORT)\n"
        "    report['criteria'] = [dict(c) for c in REPORT['criteria']]\n"
        "    return report\n",
    )

    _write(
        gen / "test-author" / "test_author.py",
        logger
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log('author_test')\n"
        "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-W-001', 'model': model,\n"
        "            'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "            'file': {'path': 'verification/widget/generated-test/test_ac_w_001.py',\n"
        "                     'content': 'def test_x():\\n    pass\\n'},\n"
        "            'model_call_error': None, 'repair_attempts': 0, 'probe_findings': []}\n",
    )

    _write(
        gen / "llm-endpoint" / "llm_endpoint.py",
        logger
        + "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log('complete')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n",
    )

    _write(
        gen / "llm-vision" / "llm_vision.py",
        logger
        + "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log('complete_with_images')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n",
    )


def _report(criteria, mutation_score, mutation_error, mutation_threshold):
    return {
        "component_id": "comp-widget",
        "criteria": criteria,
        "requirement_results": {
            c["covers"]: c["result"] for c in criteria
        },
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": mutation_score,
        "mutation_error": mutation_error,
        "mutation_threshold": mutation_threshold,
        "mutation_mutants": 10 if mutation_score is not None else None,
        "mutation_killed": 6 if mutation_score is not None else None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }


def _calls(log_path):
    if not log_path.exists():
        return []
    return [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]


def _run(tmp_path, report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_repo(repo_root, log_path, report)
    bundle = {"component_id": "comp-widget"}
    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", mode="single", max_attempts=3
    )
    return result, _calls(log_path)


def test_mutation_only_failure_stops_with_mutation(tmp_path):
    report = _report(
        [{"id": "AC-W-001", "covers": "R-W-1", "kind": "generated-test", "result": "pass"}],
        0.6,
        None,
        0.8,
    )
    result, calls = _run(tmp_path, report)

    assert calls.count("generate") == 1
    assert calls.count("verify") == 1
    assert "commit_cache" not in calls

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    attempt = attempts[0]
    assert field(attempt, "outcome") == "verification_failed"
    assert field(attempt, "failed_requirements") == []
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "mutation"


def test_failed_criterion_retries_to_max_attempts(tmp_path):
    report = _report(
        [{"id": "AC-W-001", "covers": "R-W-1", "kind": "generated-test",
          "result": "fail", "failure_origin": "implementation"}],
        0.6,
        None,
        0.8,
    )
    result, calls = _run(tmp_path, report)

    assert calls.count("generate") == 3
    assert field(result, "stop_reason") == "max_attempts"
    assert field(result, "passed") is False
    assert "commit_cache" not in calls


def test_mutation_error_retries_to_max_attempts(tmp_path):
    report = _report(
        [{"id": "AC-W-001", "covers": "R-W-1", "kind": "generated-test", "result": "pass"}],
        None,
        "mutation baseline failed in the sandbox",
        0.8,
    )
    result, calls = _run(tmp_path, report)

    assert calls.count("generate") == 3
    assert field(result, "stop_reason") == "max_attempts"
    assert field(result, "passed") is False
    assert "commit_cache" not in calls