# hotdocs-criterion: sha256:1d9cff79bdffbe0f642a3c622bcf8d4c1162d9b67314c1bbb7375800db541deb
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "def _log(fn):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'fn': fn}) + '\\n')\n"
)

ENV_MESSAGE = "javascript needs node >= 24"


def _generation_result(files, model_call_error):
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:h",
        "model": "m",
        "prompt_version": "v1",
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


def _verification_report():
    return {
        "component_id": "comp-widget",
        "criteria": [
            {
                "id": "AC-W-1",
                "covers": "R-W-1",
                "kind": "generated-test",
                "result": "fail",
                "failure_origin": "environment",
                "failure_detail": {"message": ENV_MESSAGE},
            },
            {
                "id": "AC-W-2",
                "covers": "R-W-2",
                "kind": "generated-test",
                "result": "fail",
                "failure_origin": "implementation",
                "failure_detail": None,
            },
        ],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "fail",
    }


def _write(repo_root, slug, module, log, body):
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log)) + "\n" + LOG_HELPER + body
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _plant(repo_root, log, gen_result):
    _write(
        repo_root, "generator", "generator", log,
        "GEN_RESULT = " + repr(gen_result) + "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generate')\n"
        "    return GEN_RESULT\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache')\n"
        "    return None\n",
    )
    _write(
        repo_root, "agentic-generator", "agentic_generator", log,
        "GEN_RESULT = " + repr(gen_result) + "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log('generate_agentic')\n"
        "    return GEN_RESULT\n",
    )
    _write(
        repo_root, "surface-checker", "surface_checker", log,
        "GATE_VERSION = " + repr("surface-checker@1.2.0") + "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface')\n"
        "    return " + repr({"ok": True, "findings": []}) + "\n",
    )
    _write(
        repo_root, "verifier-orchestrator", "verifier_orchestrator", log,
        "GATE_VERSION = " + repr("verifier-orchestrator@5.0.0") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "REPORT = " + repr(_verification_report()) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify')\n"
        "    return REPORT\n",
    )
    _write(
        repo_root, "test-author", "test_author", log,
        "GATE_VERSION = " + repr("generated_test@3.0.0") + "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log('author_test')\n"
        "    return " + repr({"authored": "t"}) + "\n",
    )
    _write(
        repo_root, "llm-endpoint", "llm_endpoint", log,
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log('complete')\n"
        "    return " + repr({"text": "pass", "model": "m", "backend": "injected",
                              "model_call_error": None}) + "\n",
    )
    _write(
        repo_root, "llm-vision", "llm_vision", log,
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log('complete_with_images')\n"
        "    return " + repr({"text": "pass", "model": "m", "backend": "injected",
                              "model_call_error": None}) + "\n",
    )


def _calls(log):
    p = Path(log)
    if not p.exists():
        return []
    return [json.loads(line)["fn"] for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_environment_failed_criterion_stops_loop_and_is_not_a_failed_requirement(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _plant(repo_root, log, _generation_result({"widget.py": "X = 1"}, None))

    bundle = {"component_id": "comp-widget"}
    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", mode="single", max_attempts=3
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


def test_environment_generation_error_stops_loop(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _plant(
        repo_root, log,
        _generation_result({}, {"category": "environment", "message": ENV_MESSAGE}),
    )

    bundle = {"component_id": "comp-widget"}
    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", mode="single", max_attempts=3
    )

    calls = _calls(log)
    assert calls.count("generate") == 1
    assert calls.count("verify") == 0

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert attempts[0]["outcome"] == "generation_failed"
    assert field(result, "stop_reason") == "environment"