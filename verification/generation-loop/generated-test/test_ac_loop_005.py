# hotdocs-criterion: sha256:d7b7fe3632fcad04bb9ac944ed4a0efed8584c624b631ffebf1fb2461ba63c70
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-foo"
MODEL = "mock-model"

EXPECTED_ATTEMPT_KEYS = {
    "number",
    "outcome",
    "retry_feedback",
    "error_category",
    "surface_ok",
    "overall",
    "failed_requirements",
    "transcript_sha256",
}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def generator_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "_state = {'calls': 0}\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def _result(files, model_call_error, transcript, retry_feedback, model):\n"
        "    return {\n"
        "        'component_id': " + repr(COMPONENT_ID) + ",\n"
        "        'spec_bundle_hash': 'sha256:bundle',\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': files,\n"
        "        'model_call_error': model_call_error,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': transcript,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _state['calls'] += 1\n"
        "    _log({'fn': 'generate', 'call': _state['calls'], 'feedback': retry_feedback})\n"
        "    if _state['calls'] == 1:\n"
        "        return _result({}, {'category': 'truncated_response', 'message': 'reply was truncated'}, None, retry_feedback, model)\n"
        "    return _result({'foo.py': 'def foo():\\n    return 1\\n'}, None, 'sha256:t2', retry_feedback, model)\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'fn': 'commit_cache'})\n"
        "    return None\n"
    )


def surface_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'fn': 'check_surface', 'component_id': component_id}) + '\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )


def verifier_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'fn': 'verify', 'component_id': component_id}) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [\n"
        "            {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'},\n"
        "        ],\n"
        "        'requirement_results': {'R-FOO-001': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': 1.0,\n"
        "        'mutation_error': None,\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "        'marker': 'verify-result',\n"
        "    }\n"
    )


def read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_loop_005_on_attempt_and_attempt_records(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    write(repo_root / "gen" / "generator" / "generator.py", generator_source(log_path))
    write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_source(log_path))
    write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        verifier_source(log_path),
    )

    calls = []

    def callback(attempt, generation_result, verification_report):
        calls.append((attempt, generation_result, verification_report))

    bundle = {"component_id": COMPONENT_ID, "spec_bundle_hash": "sha256:bundle"}

    result = generation_loop.run_attempts(
        COMPONENT_ID,
        bundle,
        repo_root,
        MODEL,
        on_attempt=callback,
    )

    # The stand-ins actually ran.
    log = read_log(log_path)
    assert [e["call"] for e in log if e["fn"] == "generate"] == [1, 2]
    assert len([e for e in log if e["fn"] == "check_surface"]) == 1
    assert len([e for e in log if e["fn"] == "verify"]) == 1

    # The callback was called twice.
    assert len(calls) == 2

    first_attempt, first_gen, first_report = calls[0]
    second_attempt, second_gen, second_report = calls[1]

    # First call's report is None; second's is the verify result.
    assert first_report is None
    assert second_report is not None
    assert field(second_report, "overall") == "pass"
    assert field(second_report, "marker") == "verify-result"
    assert second_report is field(result, "verification_report")

    # Generation results passed to the callback are the stand-in's.
    assert field(first_gen, "model_call_error")["category"] == "truncated_response"
    assert field(second_gen, "transcript_sha256") == "sha256:t2"

    # Attempts numbered 1 and 2 with transcript_sha256 None and "sha256:t2".
    assert first_attempt["number"] == 1
    assert second_attempt["number"] == 2
    assert first_attempt["transcript_sha256"] is None
    assert second_attempt["transcript_sha256"] == "sha256:t2"

    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert [a["number"] for a in attempts] == [1, 2]
    assert [a["transcript_sha256"] for a in attempts] == [None, "sha256:t2"]

    # An attempt whose generation made no files.
    assert attempts[0]["surface_ok"] is None
    assert attempts[0]["overall"] is None
    assert attempts[0]["failed_requirements"] == []
    assert attempts[0]["error_category"] == "truncated_response"

    # The result's generation_result is the second generation result.
    assert field(result, "generation_result") is second_gen
    assert field(field(result, "generation_result"), "transcript_sha256") == "sha256:t2"

    # to_dict() gives attempt entries with exactly the stated keys.
    as_dict = result.to_dict()
    assert isinstance(as_dict, dict)
    dict_attempts = as_dict["attempts"]
    assert len(dict_attempts) == 2
    for entry in dict_attempts:
        assert isinstance(entry, dict)
        keys = set(entry.keys())
        assert EXPECTED_ATTEMPT_KEYS <= keys
        assert keys - EXPECTED_ATTEMPT_KEYS <= {"reauthored_tests"}
    assert [e["number"] for e in dict_attempts] == [1, 2]
    assert [e["transcript_sha256"] for e in dict_attempts] == [None, "sha256:t2"]