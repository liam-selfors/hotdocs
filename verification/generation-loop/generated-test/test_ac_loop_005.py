# hotdocs-criterion: sha256:5df0d3fd37fb08e0beb093e64ebab2b9bfec8305531d26ea08b202e303bcffa6
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


_LOG_HELPER = (
    "import json\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry) + '\\n')\n"
)


def _plant_stand_ins(repo_root, log_path):
    head = "LOG = " + repr(str(log_path)) + "\n" + _LOG_HELPER

    generator_src = (
        head
        + "GATE_VERSION = " + repr("generator@3.2.0") + "\n"
        + "PROMPT_VERSION = " + repr("v12") + "\n"
        + "_calls = [0]\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    _calls[0] += 1\n"
        + "    n = _calls[0]\n"
        + "    result = {\n"
        + "        'component_id': " + repr("comp-widget") + ",\n"
        + "        'spec_bundle_hash': " + repr("sha256:bundle") + ",\n"
        + "        'model': model,\n"
        + "        'prompt_version': " + repr("v12") + ",\n"
        + "        'cache_hit': False,\n"
        + "        'files': {},\n"
        + "        'model_call_error': None,\n"
        + "        'refused': None,\n"
        + "        'retry_feedback': retry_feedback,\n"
        + "        'mode': " + repr("single") + ",\n"
        + "        'transcript_sha256': None,\n"
        + "        'turns': 1,\n"
        + "        'tool_calls': 0,\n"
        + "        'isolation': None,\n"
        + "    }\n"
        + "    if n == 1:\n"
        + "        result['model_call_error'] = {'category': " + repr("truncated_response")
        + ", 'message': " + repr("reply was truncated") + "}\n"
        + "    else:\n"
        + "        result['files'] = {" + repr("widget.py") + ": " + repr("X = 1\n") + "}\n"
        + "        result['transcript_sha256'] = " + repr("sha256:t2") + "\n"
        + "    _log({'fn': 'generate', 'n': n, 'id': id(result)})\n"
        + "    return result\n"
        + "def commit_cache(result, repo_root=None):\n"
        + "    _log({'fn': 'commit_cache', 'id': id(result)})\n"
        + "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    surface_src = (
        head
        + "GATE_VERSION = " + repr("surface-checker@1.2.0") + "\n"
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + "    report = {'ok': True, 'findings': []}\n"
        + "    _log({'fn': 'check_surface', 'id': id(report), 'component_id': component_id})\n"
        + "    return report\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verifier_src = (
        head
        + "GATE_VERSION = " + repr("verifier-orchestrator@5.0.0") + "\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    report = {\n"
        + "        'component_id': component_id,\n"
        + "        'criteria': [{'id': " + repr("AC-WIDGET-001") + ", 'covers': " + repr("R-WIDGET-001")
        + ", 'kind': " + repr("compiled") + ", 'result': " + repr("pass") + "}],\n"
        + "        'requirement_results': {" + repr("R-WIDGET-001") + ": " + repr("pass") + "},\n"
        + "        'interface_drift': False,\n"
        + "        'mutation_score': 0.95,\n"
        + "        'mutation_error': None,\n"
        + "        'mutation_threshold': 0.8,\n"
        + "        'mutation_mutants': 20,\n"
        + "        'mutation_killed': 19,\n"
        + "        'mutation_survivors': [" + repr("widget.py:1: 1 -> 2") + "],\n"
        + "        'assets': [],\n"
        + "        'drivers': [],\n"
        + "        'overall': " + repr("pass") + ",\n"
        + "    }\n"
        + "    _log({'fn': 'verify', 'id': id(report), 'component_id': component_id})\n"
        + "    return report\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    agentic_src = (
        head
        + "AGENT_PROMPT_VERSION = " + repr("agent-v2") + "\n"
        + "CONTAINER_ENGINES = (" + repr("/nonexistent/engine") + ",)\n"
        + "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        + "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        + "                     wall_seconds=1800.0, claude_command='claude'):\n"
        + "    _log({'fn': 'generate_agentic'})\n"
        + "    raise AssertionError('agentic mode not expected')\n"
    )
    _write(repo_root / "gen" / "agentic-generator" / "agentic_generator.py", agentic_src)

    test_author_src = (
        head
        + "GATE_VERSION = " + repr("generated_test@3.0.0") + "\n"
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        + "    _log({'fn': 'author_test'})\n"
        + "    return {'component_id': " + repr("comp-widget") + ", 'criterion_id': " + repr("AC-WIDGET-001")
        + ", 'model': model, 'seed': seed, 'prompt_version': " + repr("v1")
        + ", 'cache_hit': False, 'file': None, 'model_call_error': {'category': " + repr("network")
        + ", 'message': " + repr("stand-in") + "}, 'repair_attempts': 0, 'probe_findings': []}\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", test_author_src)

    endpoint_src = (
        head
        + "DEFAULT_TIMEOUT_SECONDS = 600\n"
        + "def complete(prompt, model, *, backend=None, **params):\n"
        + "    _log({'fn': 'complete'})\n"
        + "    return {'text': " + repr("pass") + ", 'model': model, 'backend': " + repr("stand-in")
        + ", 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        head
        + "SUPPORTED_PROVIDERS = (" + repr("anthropic") + ", " + repr("openai") + ", "
        + repr("openai-compatible") + ", " + repr("claude-cli") + ")\n"
        + "MAX_IMAGES = 8\n"
        + "MAX_IMAGE_BYTES = 5000000\n"
        + "def complete_with_images(prompt, images, model, *, repo_root=None, claude_command='claude', backend=None):\n"
        + "    _log({'fn': 'complete_with_images'})\n"
        + "    return {'text': " + repr("pass") + ", 'model': model, 'backend': " + repr("injected")
        + ", 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


EXPECTED_ATTEMPT_KEYS = {
    "number", "outcome", "retry_feedback", "error_category", "surface_ok",
    "overall", "failed_requirements", "transcript_sha256",
}


def test_ac_loop_005_on_attempt_and_attempt_records(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _plant_stand_ins(repo_root, log_path)

    calls = []

    def callback(attempt, generation_result, verification_report):
        calls.append((attempt, generation_result, verification_report))

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "stand-in-model",
        on_attempt=callback,
    )

    log = _read_log(log_path)
    gen_entries = [e for e in log if e["fn"] == "generate"]
    verify_entries = [e for e in log if e["fn"] == "verify"]
    assert [e["n"] for e in gen_entries] == [1, 2]
    assert len(verify_entries) == 1

    # The callback was called twice.
    assert len(calls) == 2

    # First call's report is None; second's is the verify result itself.
    assert calls[0][2] is None
    second_report = calls[1][2]
    assert second_report is not None
    assert id(second_report) == verify_entries[0]["id"]
    assert field(second_report, "overall") == "pass"

    # The generation results passed are the very objects generate returned.
    assert id(calls[0][1]) == gen_entries[0]["id"]
    assert id(calls[1][1]) == gen_entries[1]["id"]

    # Attempts numbered 1 and 2, transcript_sha256 None then "sha256:t2".
    cb_attempts = [c[0] for c in calls]
    assert [field(a, "number") for a in cb_attempts] == [1, 2]
    assert [field(a, "transcript_sha256") for a in cb_attempts] == [None, "sha256:t2"]

    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert [field(a, "number") for a in attempts] == [1, 2]
    assert [field(a, "transcript_sha256") for a in attempts] == [None, "sha256:t2"]

    # generation_result is the second generation result.
    gen_result = field(result, "generation_result")
    assert gen_result is calls[1][1]
    assert id(gen_result) == gen_entries[1]["id"]
    assert field(gen_result, "transcript_sha256") == "sha256:t2"

    # to_dict() attempts each carry the documented keys.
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