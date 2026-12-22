# hotdocs-criterion: sha256:a1cae258b368cce20a20d0e9840fe9f22d32ca8f0fda4db24699fdcd395e2fbb
# AC-LOOP-012: a verification_failed attempt that fails the same way as the
# previous verification_failed attempt ends the loop with repeated_failure;
# differing details, an absent failure_detail, or an intervening
# surface_failed attempt do not.

import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


_RECORD_HELPER = (
    "import json\n"
    "\n"
    "def _record(log_path, entry):\n"
    "    with open(log_path, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
    "    with open(log_path, 'r', encoding='utf-8') as fh:\n"
    "        return len([ln for ln in fh.read().splitlines() if ln.strip()])\n"
    "\n"
)


def _generator_source(gen_log, commit_log):
    return (
        _RECORD_HELPER
        + "GEN_LOG = " + repr(str(gen_log)) + "\n"
        + "COMMIT_LOG = " + repr(str(commit_log)) + "\n"
        + "\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    _record(GEN_LOG, {'model': model, 'retry_feedback': retry_feedback})\n"
        + "    return {\n"
        + "        'component_id': 'comp-widget',\n"
        + "        'spec_bundle_hash': 'sha256:abc',\n"
        + "        'model': model,\n"
        + "        'prompt_version': 'v12',\n"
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
        + "    }\n"
        + "\n"
        + "def commit_cache(result, repo_root=None):\n"
        + "    _record(COMMIT_LOG, {'called': True})\n"
        + "    return None\n"
    )


def _surface_source(surface_log, fail_calls):
    return (
        _RECORD_HELPER
        + "SURFACE_LOG = " + repr(str(surface_log)) + "\n"
        + "FAIL_CALLS = " + repr(list(fail_calls)) + "\n"
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        + "\n"
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + "    n = _record(SURFACE_LOG, {'component_id': component_id})\n"
        + "    if n in FAIL_CALLS:\n"
        + "        return {'ok': False, 'findings': [{'kind': 'import_error', 'message': 'cannot import widget'}]}\n"
        + "    return {'ok': True, 'findings': []}\n"
    )


def _verifier_source(verify_log, actuals, with_detail):
    return (
        _RECORD_HELPER
        + "VERIFY_LOG = " + repr(str(verify_log)) + "\n"
        + "ACTUALS = " + repr(actuals) + "\n"
        + "WITH_DETAIL = " + repr(with_detail) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    n = _record(VERIFY_LOG, {'component_id': component_id})\n"
        + "    criterion = {\n"
        + "        'id': 'AC-W-1',\n"
        + "        'covers': 'R-W-1',\n"
        + "        'kind': 'generated-test',\n"
        + "        'result': 'fail',\n"
        + "        'failure_origin': 'implementation',\n"
        + "    }\n"
        + "    if WITH_DETAIL:\n"
        + "        actual = ACTUALS[n - 1] if ACTUALS is not None else 'attribute'\n"
        + "        criterion['failure_detail'] = {\n"
        + "            'message': 'kind differs',\n"
        + "            'expected': 'value_conflict',\n"
        + "            'actual': actual,\n"
        + "        }\n"
        + "    return {\n"
        + "        'component_id': component_id,\n"
        + "        'criteria': [criterion],\n"
        + "        'requirement_results': {'R-W-1': 'fail'},\n"
        + "        'interface_drift': False,\n"
        + "        'interface_drift_findings': [],\n"
        + "        'mutation_score': 1.0,\n"
        + "        'mutation_error': None,\n"
        + "        'mutation_threshold': 0.8,\n"
        + "        'mutation_mutants': 1,\n"
        + "        'mutation_killed': 1,\n"
        + "        'mutation_survivors': [],\n"
        + "        'assets': [],\n"
        + "        'drivers': [],\n"
        + "        'overall': 'fail',\n"
        + "    }\n"
    )


def _test_author_source(log):
    return (
        _RECORD_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        + "\n"
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        + "    _record(LOG, {'model': model})\n"
        + "    return {\n"
        + "        'component_id': 'comp-widget',\n"
        + "        'criterion_id': 'AC-W-1',\n"
        + "        'model': model,\n"
        + "        'seed': seed,\n"
        + "        'prompt_version': 'v1',\n"
        + "        'cache_hit': False,\n"
        + "        'file': None,\n"
        + "        'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        + "        'repair_attempts': 0,\n"
        + "        'probe_findings': [],\n"
        + "    }\n"
    )


def _llm_endpoint_source(log):
    return (
        _RECORD_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "DEFAULT_TIMEOUT_SECONDS = 600\n"
        + "\n"
        + "def complete(prompt, model, *, backend=None, **params):\n"
        + "    _record(LOG, {'model': model})\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n"
    )


def _llm_vision_source(log):
    return (
        _RECORD_HELPER
        + "LOG = " + repr(str(log)) + "\n"
        + "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        + "MAX_IMAGES = 8\n"
        + "MAX_IMAGE_BYTES = 5000000\n"
        + "\n"
        + "def complete_with_images(prompt, images, model, *, repo_root=None, claude_command='claude', backend=None):\n"
        + "    _record(LOG, {'model': model})\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )


def _count(log_path):
    p = Path(log_path)
    if not p.exists():
        return 0
    return len([ln for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()])


def _setup(tmp_path, surface_fail_calls=(), actuals=None, with_detail=True):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    paths = {
        "gen": logs / "generate.log",
        "commit": logs / "commit.log",
        "surface": logs / "surface.log",
        "verify": logs / "verify.log",
        "author": logs / "author.log",
        "llm": logs / "llm.log",
        "vision": logs / "vision.log",
    }
    gen = repo_root / "gen"
    _write(gen / "generator" / "generator.py",
           _generator_source(paths["gen"], paths["commit"]))
    _write(gen / "surface-checker" / "surface_checker.py",
           _surface_source(paths["surface"], surface_fail_calls))
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py",
           _verifier_source(paths["verify"], actuals, with_detail))
    _write(gen / "test-author" / "test_author.py", _test_author_source(paths["author"]))
    _write(gen / "llm-endpoint" / "llm_endpoint.py", _llm_endpoint_source(paths["llm"]))
    _write(gen / "llm-vision" / "llm_vision.py", _llm_vision_source(paths["vision"]))
    return repo_root, paths


def _bundle():
    return {"component_id": "comp-widget", "spec_bundle_hash": "sha256:abc", "hint_code": None}


def _run(repo_root):
    return generation_loop.run_attempts(
        "comp-widget", _bundle(), repo_root, "m", mode="single", max_attempts=3
    )


def _outcomes(result):
    return [field(a, "outcome") for a in field(result, "attempts")]


def test_same_failure_twice_stops_with_repeated_failure(tmp_path):
    repo_root, logs = _setup(tmp_path)
    result = _run(repo_root)

    assert _count(logs["gen"]) == 2
    assert _count(logs["verify"]) == 2
    assert _outcomes(result) == ["verification_failed", "verification_failed"]
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "repeated_failure"


def test_differing_failure_detail_runs_to_max_attempts(tmp_path):
    repo_root, logs = _setup(tmp_path, actuals=["a1", "a2", "a3"])
    result = _run(repo_root)

    assert _count(logs["gen"]) == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_absent_failure_detail_runs_to_max_attempts(tmp_path):
    repo_root, logs = _setup(tmp_path, with_detail=False)
    result = _run(repo_root)

    assert _count(logs["gen"]) == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_intervening_surface_failure_runs_to_max_attempts(tmp_path):
    repo_root, logs = _setup(tmp_path, surface_fail_calls=[2])
    result = _run(repo_root)

    assert _count(logs["gen"]) == 3
    assert _outcomes(result) == [
        "verification_failed",
        "surface_failed",
        "verification_failed",
    ]
    assert field(result, "stop_reason") == "max_attempts"