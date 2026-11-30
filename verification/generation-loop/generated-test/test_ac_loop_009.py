# hotdocs-criterion: sha256:a1a4e3d9e23675793e27c5c32960f0e3147e37a8c5b4515e85eb4e701ab9eb95
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_header(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': name}) + '\\n')\n"
        "\n"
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


def _verification_report():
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
                "failure_detail": {"message": "assertion failed"},
            },
        ],
        "requirement_results": {"R-W-1": "fail", "R-W-2": "fail"},
        "interface_drift": False,
        "mutation_score": None,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": "fail",
    }


def _plant(repo_root, log_path, generation_result):
    header = _log_header(log_path)
    gen = repo_root / "gen"

    _write(
        gen / "generator" / "generator.py",
        header
        + "GATE_VERSION = 'generator@3.2.0'\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    _log('generate')\n"
        + "    return " + repr(generation_result) + "\n"
        + "\n"
        + "def commit_cache(result, repo_root=None):\n"
        + "    _log('commit_cache')\n"
        + "    return None\n",
    )
    _write(
        gen / "agentic-generator" / "agentic_generator.py",
        header
        + "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        + "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        + "                     wall_seconds=1800.0, claude_command='claude'):\n"
        + "    _log('generate_agentic')\n"
        + "    return " + repr(generation_result) + "\n",
    )
    _write(
        gen / "surface-checker" / "surface_checker.py",
        header
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + "    _log('check_surface')\n"
        + "    return {'ok': True, 'findings': []}\n",
    )
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        header
        + "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log('verify')\n"
        + "    return " + repr(_verification_report()) + "\n",
    )
    _write(
        gen / "test-author" / "test_author.py",
        header
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        + "    _log('author_test')\n"
        + "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-W-001',\n"
        + "            'model': model, 'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
        + "            'file': None, 'model_call_error': {'category': 'network', 'message': 'x'},\n"
        + "            'repair_attempts': 0, 'probe_findings': []}\n",
    )
    _write(
        gen / "llm-endpoint" / "llm_endpoint.py",
        header
        + "def complete(prompt, model, *, backend=None, **params):\n"
        + "    _log('complete')\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n",
    )
    _write(
        gen / "llm-vision" / "llm_vision.py",
        header
        + "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        + "                         claude_command='claude', backend=None):\n"
        + "    _log('complete_with_images')\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n",
    )


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line)["call"] for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_environment_failure_origin_stops_loop(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant(repo_root, log_path, _generation_result({"widget.py": "X = 1"}, None))

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m", max_attempts=3
    )

    calls = _calls(log_path)
    assert calls.count("generate") == 1
    assert calls.count("verify") == 1
    assert calls.count("commit_cache") == 0

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    attempt = attempts[0]
    assert field(attempt, "outcome") == "verification_failed"
    assert field(attempt, "failed_requirements") == ["R-W-2"]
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
            {}, {"category": "environment", "message": "javascript needs node >= 24"}
        ),
    )

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m", max_attempts=3
    )

    calls = _calls(log_path)
    assert calls.count("generate") == 1
    assert calls.count("verify") == 0

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "generation_failed"
    assert field(result, "stop_reason") == "environment"