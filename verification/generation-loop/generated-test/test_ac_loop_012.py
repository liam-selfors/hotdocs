# hotdocs-criterion: sha256:ce6d1a6cc6fef821588d6605706d512c1bdb3e36b20367d98118874a63279def
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


LOG_HELPER = (
    "def _log(name, payload):\n"
    "    entry = {'call': name}\n"
    "    entry.update(payload)\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry, default=repr) + '\\n')\n"
)


def _plant(repo_root, log_path, details, surface_fail_on=None):
    """Write stand-in modules under repo_root/gen/.

    details: list of failure_detail values for the verify stand-in's
    1st, 2nd, 3rd... call (the last repeats).
    surface_fail_on: the 1-based check_surface call that fails, or None.
    """
    header = "import json\nLOG = " + repr(str(log_path)) + "\n" + LOG_HELPER

    gen_result = (
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:h',\n"
        "        'model': model,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'X = 1'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': MODE,\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
    )

    generator_src = (
        header
        + "MODE = 'single'\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    _log('generate', {'model': model, 'feedback': retry_feedback})\n"
        + gen_result
        + "def commit_cache(result, repo_root=None):\n"
        + "    _log('commit_cache', {})\n"
        + "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    agentic_src = (
        header
        + "MODE = 'agentic'\n"
        + "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        + "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        + "                     wall_seconds=1800.0, claude_command='claude'):\n"
        + "    _log('generate_agentic', {'model': model, 'feedback': retry_feedback})\n"
        + gen_result
    )
    _write(repo_root / "gen" / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        header
        + "FAIL_ON = " + repr(surface_fail_on) + "\n"
        + "_count = [0]\n"
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + "    _count[0] += 1\n"
        + "    _log('check_surface', {'component_id': component_id, 'n': _count[0]})\n"
        + "    if FAIL_ON is not None and _count[0] == FAIL_ON:\n"
        + "        return {'ok': False, 'findings': [{'kind': 'import_error', 'message': 'm'}]}\n"
        + "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verify_src = (
        header
        + "DETAILS = " + repr(details) + "\n"
        + "_count = [0]\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        + "    i = _count[0]\n"
        + "    _count[0] += 1\n"
        + "    _log('verify', {'component_id': component_id, 'n': _count[0]})\n"
        + "    detail = DETAILS[min(i, len(DETAILS) - 1)]\n"
        + "    crit = {'id': 'AC-W-1', 'covers': 'R-W-1', 'kind': 'generated-test',\n"
        + "            'result': 'fail', 'failure_origin': 'implementation',\n"
        + "            'failure_detail': detail}\n"
        + "    return {\n"
        + "        'component_id': component_id,\n"
        + "        'criteria': [crit],\n"
        + "        'requirement_results': {'R-W-1': 'fail'},\n"
        + "        'interface_drift': False,\n"
        + "        'interface_drift_findings': [],\n"
        + "        'mutation_score': 1.0,\n"
        + "        'mutation_error': None,\n"
        + "        'mutation_threshold': 0.8,\n"
        + "        'mutation_mutants': 10,\n"
        + "        'mutation_killed': 10,\n"
        + "        'mutation_survivors': [],\n"
        + "        'assets': [],\n"
        + "        'drivers': [],\n"
        + "        'containment': 'contained by the caller',\n"
        + "        'overall': 'fail',\n"
        + "    }\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    author_src = (
        header
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        + "    _log('author_test', {'model': model})\n"
        + "    return {'authored': 'by-stand-in'}\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        header
        + "def complete(prompt, model, *, backend=None, **params):\n"
        + "    _log('complete', {'model': model})\n"
        + "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        header
        + "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        + "                         claude_command='claude', backend=None):\n"
        + "    _log('complete_with_images', {'model': model})\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)


def _calls(log_path, name):
    if not log_path.exists():
        return []
    out = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry["call"] == name:
                out.append(entry)
    return out


def _detail(actual):
    return {"message": "kind differs", "expected": "value_conflict", "actual": actual}


def _run(repo_root):
    return generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
        max_attempts=3,
    )


def _setup(tmp_path, name):
    repo_root = tmp_path / name / "repo"
    repo_root.mkdir(parents=True)
    log_path = tmp_path / name / "calls.log"
    assert not (repo_root / "verification" / "widget").exists()
    return repo_root, log_path


def test_same_failure_twice_stops_with_repeated_failure(tmp_path):
    repo_root, log_path = _setup(tmp_path, "repeat")
    _plant(repo_root, log_path, [_detail("attribute")])

    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 2
    assert len(_calls(log_path, "verify")) == 2
    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert [a["outcome"] for a in attempts] == ["verification_failed", "verification_failed"]
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "repeated_failure"


def test_differing_failure_detail_runs_to_max_attempts(tmp_path):
    repo_root, log_path = _setup(tmp_path, "differ")
    _plant(repo_root, log_path, [_detail("a1"), _detail("a2"), _detail("a3")])

    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_absent_failure_detail_is_never_a_repeat(tmp_path):
    repo_root, log_path = _setup(tmp_path, "nodetail")
    _plant(repo_root, log_path, [None])

    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_surface_failure_between_breaks_the_repeat(tmp_path):
    repo_root, log_path = _setup(tmp_path, "surface")
    _plant(repo_root, log_path, [_detail("attribute")], surface_fail_on=2)

    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 3
    attempts = field(result, "attempts")
    assert [a["outcome"] for a in attempts] == [
        "verification_failed", "surface_failed", "verification_failed",
    ]
    assert field(result, "stop_reason") == "max_attempts"