# hotdocs-criterion: sha256:13286735b2e357d5238847412aaa9ef9cad335e1af27071a088acc4a46465850
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


ATTEMPT_KEYS = {
    "number",
    "outcome",
    "retry_feedback",
    "error_category",
    "surface_ok",
    "overall",
    "failed_requirements",
    "transcript_sha256",
}


def _common_src(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "def _count(kind):\n"
        "    try:\n"
        "        with open(LOG, encoding='utf-8') as fh:\n"
        "            lines = fh.read().splitlines()\n"
        "    except FileNotFoundError:\n"
        "        return 0\n"
        "    return sum(1 for line in lines if line.strip() and json.loads(line)['call'] == kind)\n"
        "\n"
    )


def _generator_src(log_path):
    return _common_src(log_path) + (
        "def _result(model, retry_feedback, files, error, sha):\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'spec_bundle_hash': 'sha256:bundle',\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': files,\n"
        "        'model_call_error': error,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': sha,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    n = _count('generate')\n"
        "    _log({'call': 'generate', 'n': n + 1, 'retry_feedback': retry_feedback})\n"
        "    if n == 0:\n"
        "        return _result(model, retry_feedback, {},\n"
        "                       {'category': 'truncated_response', 'message': 'reply was truncated'},\n"
        "                       None)\n"
        "    return _result(model, retry_feedback, {'foo.py': 'X = 1\\n'}, None, 'sha256:t2')\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'call': 'commit_cache'})\n"
        "    return None\n"
    )


def _surface_src(log_path):
    return _common_src(log_path) + (
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'call': 'check_surface', 'component_id': component_id})\n"
        "    return {'ok': True, 'findings': []}\n"
        "\n"
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
    )


def _verifier_src(log_path):
    return _common_src(log_path) + (
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id})\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [\n"
        "            {'id': 'AC-FOO-001', 'covers': 'R-FOO-001', 'kind': 'compiled', 'result': 'pass'},\n"
        "        ],\n"
        "        'requirement_results': {'R-FOO-001': 'pass'},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 0.92,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 25,\n"
        "        'mutation_killed': 23,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'pass',\n"
        "    }\n"
        "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_loop_005_on_attempt_and_attempt_entries(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write(repo_root / "gen" / "generator" / "generator.py", _generator_src(log_path))
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", _surface_src(log_path))
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        _verifier_src(log_path),
    )

    calls = []

    def callback(attempt, generation_result, verification_report):
        calls.append((attempt, generation_result, verification_report))

    bundle = {"component_id": "comp-foo", "spec_bundle_hash": "sha256:bundle", "hint_code": None}

    result = generation_loop.run_attempts(
        "comp-foo",
        bundle,
        repo_root,
        "claude-sonnet-5",
        mode="single",
        max_attempts=3,
        on_attempt=callback,
    )

    # The stand-ins really ran: two generations, one surface check, one verify.
    log = _read_log(log_path)
    kinds = [entry["call"] for entry in log]
    assert kinds.count("generate") == 2
    assert kinds.count("check_surface") == 1
    assert kinds.count("verify") == 1

    # The callback was called twice.
    assert len(calls) == 2

    first_attempt, first_gen, first_report = calls[0]
    second_attempt, second_gen, second_report = calls[1]

    # First call's report argument is None; second's is the verify result.
    assert first_report is None
    assert second_report is not None
    assert field(second_report, "overall") == "pass"
    assert field(result, "verification_report") is second_report

    # The generation results passed to the callback are the stand-in's.
    first_error = field(first_gen, "model_call_error")
    assert field(first_error, "category") == "truncated_response"
    assert field(second_gen, "transcript_sha256") == "sha256:t2"

    # The result's generation_result is the second generation result itself.
    assert field(result, "generation_result") is second_gen

    # The attempts are numbered 1 and 2 with transcript_sha256 None and "sha256:t2".
    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert field(attempts[0], "number") == 1
    assert field(attempts[1], "number") == 2
    assert field(attempts[0], "transcript_sha256") is None
    assert field(attempts[1], "transcript_sha256") == "sha256:t2"

    # The callback got each attempt's own entry.
    assert field(first_attempt, "number") == 1
    assert field(second_attempt, "number") == 2
    assert field(first_attempt, "transcript_sha256") is None
    assert field(second_attempt, "transcript_sha256") == "sha256:t2"

    # An attempt whose generation made no files.
    assert field(attempts[0], "surface_ok") is None
    assert field(attempts[0], "overall") is None
    assert field(attempts[0], "failed_requirements") == []

    # to_dict() gives attempts with exactly the stated keys.
    as_dict = result.to_dict()
    assert isinstance(as_dict, dict)
    dict_attempts = as_dict["attempts"]
    assert len(dict_attempts) == 2
    for entry in dict_attempts:
        assert isinstance(entry, dict)
        # `reauthored_tests` (R-LOOP-007) is the interface's later addition to
        # each attempt entry; every other key must be exactly the criterion's.
        assert set(entry.keys()) - {"reauthored_tests"} == ATTEMPT_KEYS
    assert dict_attempts[0]["number"] == 1
    assert dict_attempts[1]["number"] == 2
    assert dict_attempts[0]["transcript_sha256"] is None
    assert dict_attempts[1]["transcript_sha256"] == "sha256:t2"