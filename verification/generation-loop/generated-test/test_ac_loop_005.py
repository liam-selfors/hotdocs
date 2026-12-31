# hotdocs-criterion: sha256:7a9d7b67fcb97a607043e5b0148d7fbca155bb0afe13d0c26e99e245d9ddf5f2
import os
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import types\n"
    "\n"
    "def _log(name):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(name + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    try:\n"
    "        with open(LOG) as f:\n"
    "            return sum(1 for line in f if line.strip() == name)\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "\n"
)

GENERATOR_BODY = (
    "def _result(component_id, retry_feedback, files, model_call_error, transcript):\n"
    "    return types.SimpleNamespace(\n"
    "        component_id=component_id,\n"
    "        spec_bundle_hash='sha256:h',\n"
    "        model='m',\n"
    "        prompt_version='v1',\n"
    "        cache_hit=False,\n"
    "        files=files,\n"
    "        model_call_error=model_call_error,\n"
    "        refused=None,\n"
    "        retry_feedback=retry_feedback,\n"
    "        mode='single',\n"
    "        transcript_sha256=transcript,\n"
    "        turns=1,\n"
    "        tool_calls=0,\n"
    "        isolation=None,\n"
    "    )\n"
    "\n"
    "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
    "    n = _count('generate')\n"
    "    _log('generate')\n"
    "    component_id = bundle.get('component_id', 'comp-widget')\n"
    "    if n == 0:\n"
    "        return _result(component_id, retry_feedback, {},\n"
    "                       {'category': 'truncated_response', 'message': 'm'}, None)\n"
    "    return _result(component_id, retry_feedback, {'widget.py': 'X = 1'}, None, 'sha256:t2')\n"
    "\n"
    "def commit_cache(result, repo_root=None):\n"
    "    _log('commit_cache')\n"
    "    return None\n"
)

AGENTIC_BODY = (
    "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
    "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
    "                     wall_seconds=1800.0, claude_command='claude'):\n"
    "    _log('generate_agentic')\n"
    "    return types.SimpleNamespace(\n"
    "        component_id=bundle.get('component_id', 'comp-widget'), spec_bundle_hash='sha256:h',\n"
    "        model='m', prompt_version='v1', cache_hit=False, files={'widget.py': 'X = 1'},\n"
    "        model_call_error=None, refused=None, retry_feedback=retry_feedback, mode='agentic',\n"
    "        transcript_sha256=None, turns=1, tool_calls=0, isolation=None)\n"
)

SURFACE_BODY = (
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    _log('check_surface')\n"
    "    return {'ok': True, 'findings': []}\n"
)

VERIFIER_BODY = (
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify')\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
)

TEST_AUTHOR_BODY = (
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    _log('author_test')\n"
    "    return {'file': None, 'model_call_error': None}\n"
)

ENDPOINT_BODY = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    _log('complete')\n"
    "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
)

VISION_BODY = (
    "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
    "                         claude_command='claude', backend=None):\n"
    "    _log('complete_with_images')\n"
    "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
)


def write_stand_in(repo_root, slug, body, log_path):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log_path)) + "\n" + COMMON + body
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def read_log(log_path):
    if not log_path.exists():
        return []
    return [line.strip() for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_loop_005(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    write_stand_in(repo_root, "generator", GENERATOR_BODY, log_path)
    write_stand_in(repo_root, "agentic-generator", AGENTIC_BODY, log_path)
    write_stand_in(repo_root, "surface-checker", SURFACE_BODY, log_path)
    write_stand_in(repo_root, "verifier-orchestrator", VERIFIER_BODY, log_path)
    write_stand_in(repo_root, "test-author", TEST_AUTHOR_BODY, log_path)
    write_stand_in(repo_root, "llm-endpoint", ENDPOINT_BODY, log_path)
    write_stand_in(repo_root, "llm-vision", VISION_BODY, log_path)

    calls = []

    def callback(attempt, generation_result, verification_report):
        calls.append((attempt, generation_result, verification_report))

    result = generation_loop.run_attempts(
        "comp-widget",
        {"component_id": "comp-widget"},
        repo_root,
        "m",
        on_attempt=callback,
    )

    # The stand-ins ran.
    log = read_log(log_path)
    assert log.count("generate") == 2

    # The callback was called twice.
    assert len(calls) == 2
    first_attempt, first_gen, first_report = calls[0]
    second_attempt, second_gen, second_report = calls[1]

    # First call's report is None; second's is the verify result.
    assert first_report is None
    assert second_report is not None
    assert field(second_report, "overall") == "pass"
    assert field(second_report, "component_id") == "comp-widget"

    # The generation results handed over are the stand-in's, in order.
    first_error = field(first_gen, "model_call_error")
    assert field(first_error, "category") == "truncated_response"
    assert field(second_gen, "transcript_sha256") == "sha256:t2"
    assert field(second_gen, "files") == {"widget.py": "X = 1"}

    # Attempts numbered 1 and 2 with transcript_sha256 None and "sha256:t2".
    assert field(first_attempt, "number") == 1
    assert field(first_attempt, "transcript_sha256") is None
    assert field(second_attempt, "number") == 2
    assert field(second_attempt, "transcript_sha256") == "sha256:t2"

    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert [field(a, "number") for a in attempts] == [1, 2]
    assert [field(a, "transcript_sha256") for a in attempts] == [None, "sha256:t2"]

    # Result's generation_result is the second generation result.
    assert field(result, "generation_result") is second_gen
    # verification_report is the very object the callback's second call received.
    assert field(result, "verification_report") is second_report
    # surface_report equals what check_surface returned.
    assert field(result, "surface_report") == {"ok": True, "findings": []}

    # The result is an AttemptLoopResult with a to_dict().
    assert type(result).__name__ == "AttemptLoopResult"
    as_dict = result.to_dict()
    assert isinstance(as_dict, dict)
    expected_keys = {
        "number",
        "outcome",
        "retry_feedback",
        "error_category",
        "surface_ok",
        "overall",
        "failed_requirements",
        "transcript_sha256",
        "reauthored_tests",
    }
    assert len(as_dict["attempts"]) == 2
    for entry in as_dict["attempts"]:
        assert isinstance(entry, dict)
        assert set(entry.keys()) == expected_keys