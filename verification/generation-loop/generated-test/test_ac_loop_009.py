# hotdocs-criterion: sha256:e7ecdfc1911d2f48569e24b1be86d796f3e411c7706fc232a1cf4f237bd94bb7
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


LOG_HELPER = (
    "import json\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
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


def _plant(repo_root, log_path, gen_result):
    _write(
        repo_root / "gen" / "generator" / "generator.py",
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPER
        + "RESULT = " + repr(gen_result) + "\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    _log({'call': 'generate', 'model': model, 'feedback': retry_feedback})\n"
        + "    return dict(RESULT)\n"
        + "def commit_cache(result, repo_root=None):\n"
        + "    _log({'call': 'commit_cache'})\n"
        + "    return None\n",
    )
    _write(
        repo_root / "gen" / "surface-checker" / "surface_checker.py",
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPER
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + "    _log({'call': 'check_surface', 'component_id': component_id})\n"
        + "    return {'ok': True, 'findings': []}\n",
    )
    report = {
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
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPER
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "REPORT = " + repr(report) + "\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log({'call': 'verify', 'component_id': component_id})\n"
        + "    import copy\n"
        + "    return copy.deepcopy(REPORT)\n",
    )


def _calls(log_path):
    if not log_path.exists():
        return []
    return [
        json.loads(line)["call"]
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_environment_failure_in_verification_stops_loop(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant(repo_root, log_path, _generation_result({"widget.py": "X = 1"}, None))

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
        mode="single", max_attempts=3,
    )

    calls = _calls(log_path)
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


def test_environment_generation_error_stops_loop(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant(
        repo_root,
        log_path,
        _generation_result(
            {},
            {"category": "environment", "message": "javascript needs node >= 24"},
        ),
    )

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
        mode="single", max_attempts=3,
    )

    calls = _calls(log_path)
    assert calls.count("generate") == 1
    assert calls.count("verify") == 0

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert attempts[0]["outcome"] == "generation_failed"
    assert field(result, "stop_reason") == "environment"