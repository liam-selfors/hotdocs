# hotdocs-criterion: sha256:81b3fdb2b93529e27ca080495e456676192d518ab2bda204a4ba77e1f3b2d238
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_line(name):
    return (
        "    with open(LOG, 'a', encoding='utf-8') as _f:\n"
        "        _f.write(" + repr(name) + " + '\\n')\n"
    )


def _make_repo(tmp_path, criteria, mutation_score, mutation_error):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    log.write_text("", encoding="utf-8")
    header = "LOG = " + repr(str(log)) + "\n\n"

    generator_src = (
        header
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + _log_line("generate")
        + "    return {\n"
        + "        'component_id': 'comp-widget',\n"
        + "        'spec_bundle_hash': 'sha256:h',\n"
        + "        'model': 'm',\n"
        + "        'prompt_version': 'v1',\n"
        + "        'cache_hit': False,\n"
        + "        'files': " + repr({"widget.py": "X = 1"}) + ",\n"
        + "        'model_call_error': None,\n"
        + "        'refused': None,\n"
        + "        'retry_feedback': retry_feedback,\n"
        + "        'mode': 'single',\n"
        + "        'transcript_sha256': None,\n"
        + "        'turns': 1,\n"
        + "        'tool_calls': 0,\n"
        + "        'isolation': None,\n"
        + "    }\n\n\n"
        + "def commit_cache(result, repo_root=None):\n"
        + _log_line("commit_cache")
        + "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    agentic_src = (
        header
        + "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        + "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        + "                     wall_seconds=1800.0, claude_command='claude'):\n"
        + _log_line("generate_agentic")
        + "    return {\n"
        + "        'component_id': 'comp-widget',\n"
        + "        'spec_bundle_hash': 'sha256:h',\n"
        + "        'model': 'm',\n"
        + "        'prompt_version': 'v1',\n"
        + "        'cache_hit': False,\n"
        + "        'files': " + repr({"widget.py": "X = 1"}) + ",\n"
        + "        'model_call_error': None,\n"
        + "        'refused': None,\n"
        + "        'retry_feedback': retry_feedback,\n"
        + "        'mode': 'agentic',\n"
        + "        'transcript_sha256': None,\n"
        + "        'turns': 1,\n"
        + "        'tool_calls': 0,\n"
        + "        'isolation': None,\n"
        + "    }\n"
    )
    _write(repo_root / "gen" / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        header
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + _log_line("check_surface")
        + "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    mutation_threshold = 0.8 if mutation_score is not None else None
    mutation_count = 10 if mutation_score is not None else None
    verifier_src = (
        header
        + "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        + _log_line("verify")
        + "    return {\n"
        + "        'component_id': component_id,\n"
        + "        'criteria': " + repr(criteria) + ",\n"
        + "        'requirement_results': {},\n"
        + "        'interface_drift': False,\n"
        + "        'interface_drift_findings': [],\n"
        + "        'mutation_score': " + repr(mutation_score) + ",\n"
        + "        'mutation_error': " + repr(mutation_error) + ",\n"
        + "        'mutation_threshold': " + repr(0.8 if mutation_error is None else mutation_threshold) + ",\n"
        + "        'mutation_mutants': " + repr(mutation_count) + ",\n"
        + "        'mutation_killed': " + repr(mutation_count) + ",\n"
        + "        'mutation_survivors': [],\n"
        + "        'assets': [],\n"
        + "        'drivers': [],\n"
        + "        'containment': 'contained by the caller',\n"
        + "        'overall': 'fail',\n"
        + "    }\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    test_author_src = (
        header
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        + _log_line("author_test")
        + "    return {'model_call_error': None, 'file': None}\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", test_author_src)

    endpoint_src = (
        header
        + "def complete(prompt, model, *, backend=None, **params):\n"
        + _log_line("complete")
        + "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        header
        + "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        + "                         claude_command='claude', backend=None):\n"
        + _log_line("complete_with_images")
        + "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)

    return repo_root, log


def _calls(log, name):
    lines = [line for line in log.read_text(encoding="utf-8").splitlines() if line]
    return lines.count(name)


def _run(repo_root):
    return generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m", max_attempts=3
    )


def test_only_mutation_gate_failed_stops_with_mutation(tmp_path):
    criteria = [{"id": "AC-W-1", "covers": "R-W-1", "kind": "generated-test", "result": "pass"}]
    repo_root, log = _make_repo(tmp_path, criteria, 0.6, None)

    result = _run(repo_root)

    assert _calls(log, "generate") == 1
    assert _calls(log, "verify") == 1
    attempts = field(result, "attempts")
    assert len(attempts) == 1
    attempt = attempts[0]
    assert field(attempt, "outcome") == "verification_failed"
    assert field(attempt, "failed_requirements") == []
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "mutation"
    assert _calls(log, "commit_cache") == 0


def test_failed_criterion_keeps_retrying_to_max_attempts(tmp_path):
    criteria = [
        {
            "id": "AC-W-1",
            "covers": "R-W-1",
            "kind": "generated-test",
            "result": "fail",
            "failure_origin": "implementation",
            "failure_detail": None,
        }
    ]
    repo_root, log = _make_repo(tmp_path, criteria, 0.6, None)

    result = _run(repo_root)

    assert _calls(log, "generate") == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_mutation_error_is_not_a_mutation_stop(tmp_path):
    criteria = [{"id": "AC-W-1", "covers": "R-W-1", "kind": "generated-test", "result": "pass"}]
    repo_root, log = _make_repo(
        tmp_path, criteria, None, "mutation baseline failed in the sandbox"
    )

    result = _run(repo_root)

    assert _calls(log, "generate") == 3
    assert field(result, "stop_reason") == "max_attempts"