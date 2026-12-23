# hotdocs-criterion: sha256:48c0c0d22260569cdc54b47b1ab4961febb5445834a8d0bfcce5ec09ea29e21e
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_stand_ins(repo_root, log_path):
    log_line = (
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry, default=str) + '\\n')\n"
        "\n"
    )
    header = "import json\n\nLOG = " + repr(str(log_path)) + "\n\n" + log_line

    generator_src = (
        header
        + "def _count_generate():\n"
        "    n = 0\n"
        "    with open(LOG, encoding='utf-8') as fh:\n"
        "        for line in fh:\n"
        "            if json.loads(line).get('call') == 'generate':\n"
        "                n += 1\n"
        "    return n\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log({'call': 'generate', 'model': model, 'retry_feedback': retry_feedback,\n"
        "          'repo_root': str(repo_root)})\n"
        "    n = _count_generate()\n"
        "    result = {\n"
        "        'component_id': " + repr("comp-foo") + ",\n"
        "        'spec_bundle_hash': " + repr("sha256:bundle") + ",\n"
        "        'model': model,\n"
        "        'prompt_version': " + repr("v12") + ",\n"
        "        'cache_hit': False,\n"
        "        'files': {},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': list(retry_feedback) if retry_feedback else None,\n"
        "        'mode': " + repr("single") + ",\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "    if n == 1:\n"
        "        result['model_call_error'] = {'category': " + repr("truncated_response")
        + ", 'message': " + repr("reply truncated") + "}\n"
        "    else:\n"
        "        result['files'] = {" + repr("foo.py") + ": " + repr("VALUE = 1\n") + "}\n"
        "        result['transcript_sha256'] = " + repr("sha256:t2") + "\n"
        "    return result\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'call': 'commit_cache', 'repo_root': str(repo_root)})\n"
        "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    agentic_src = (
        header
        + "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log({'call': 'generate_agentic'})\n"
        "    raise AssertionError('generate_agentic must not be called in single mode')\n"
    )
    _write(repo_root / "gen" / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        header
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'call': 'check_surface', 'component_id': component_id,\n"
        "          'repo_root': str(repo_root)})\n"
        "    return {'ok': True, 'findings': []}\n"
        "\n"
        "GATE_VERSION = " + repr("surface-checker@1.2.0") + "\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verifier_src = (
        header
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id,\n"
        "          'repo_root': str(repo_root)})\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [\n"
        "            {'id': " + repr("AC-FOO-001") + ", 'covers': " + repr("R-FOO-001")
        + ", 'kind': " + repr("compiled") + ", 'result': " + repr("pass") + "},\n"
        "        ],\n"
        "        'requirement_results': {" + repr("R-FOO-001") + ": " + repr("pass") + "},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 0.95,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 20,\n"
        "        'mutation_killed': 19,\n"
        "        'mutation_survivors': [" + repr("foo.py:1: 1 -> 2") + "],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': " + repr("pass") + ",\n"
        "        'marker': " + repr("the-verify-result") + ",\n"
        "    }\n"
        "\n"
        "GATE_VERSION = " + repr("verifier-orchestrator@5.0.0") + "\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    author_src = (
        header
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log({'call': 'author_test'})\n"
        "    return {'component_id': None, 'criterion_id': None, 'model': model, 'seed': seed,\n"
        "            'prompt_version': 'v1', 'cache_hit': False, 'file': None,\n"
        "            'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "            'repair_attempts': 0, 'probe_findings': []}\n"
        "\n"
        "GATE_VERSION = " + repr("generated_test@3.0.0") + "\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        header
        + "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'call': 'complete'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in',\n"
        "            'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        header
        + "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log({'call': 'complete_with_images'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected',\n"
        "            'model_call_error': None}\n"
        "\n"
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)


def test_ac_loop_005_on_attempt_and_attempt_records(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    state = tmp_path / "state"
    state.mkdir()
    log_path = state / "calls.jsonl"
    log_path.write_text("", encoding="utf-8")
    _plant_stand_ins(repo_root, log_path)

    calls = []

    def callback(attempt, generation_result, verification_report):
        calls.append((attempt, generation_result, verification_report))

    bundle = {"component_id": "comp-foo", "spec_bundle_hash": "sha256:bundle"}
    result = generation_loop.run_attempts(
        "comp-foo", bundle, repo_root, "mock-model", on_attempt=callback
    )

    # The stand-ins ran: two generations, one surface check, one verify.
    logged = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    names = [entry["call"] for entry in logged]
    assert names.count("generate") == 2
    assert names.count("check_surface") == 1
    assert names.count("verify") == 1

    # The callback was called twice.
    assert len(calls) == 2
    (att1, gen1, rep1), (att2, gen2, rep2) = calls

    # First call's report is None; second's is the verify result.
    assert rep1 is None
    assert rep2 is not None
    assert field(rep2, "marker") == "the-verify-result"
    assert field(rep2, "overall") == "pass"
    assert rep2 is field(result, "verification_report")

    # Generation results passed to the callback are the stand-in's.
    assert field(gen1, "model_call_error")["category"] == "truncated_response"
    assert field(gen1, "transcript_sha256") is None
    assert field(gen2, "transcript_sha256") == "sha256:t2"

    # Attempts are numbered 1 and 2 with the transcript hashes copied.
    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert field(attempts[0], "number") == 1
    assert field(attempts[1], "number") == 2
    assert field(attempts[0], "transcript_sha256") is None
    assert field(attempts[1], "transcript_sha256") == "sha256:t2"

    # A file-less attempt has surface_ok and overall None and no failed ids.
    assert field(attempts[0], "surface_ok") is None
    assert field(attempts[0], "overall") is None
    assert field(attempts[0], "failed_requirements") == []

    # The callback's attempt argument is that attempt's entry.
    assert att1 == attempts[0]
    assert att2 == attempts[1]
    assert field(att1, "number") == 1
    assert field(att2, "number") == 2

    # The result's generation_result is the second generation result itself.
    gen_result = field(result, "generation_result")
    assert gen_result is gen2
    assert field(gen_result, "transcript_sha256") == "sha256:t2"

    # to_dict() attempts entries carry exactly the listed keys
    # (reauthored_tests, added by R-LOOP-007, is tolerated).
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
    }
    assert len(as_dict["attempts"]) == 2
    for entry in as_dict["attempts"]:
        assert isinstance(entry, dict)
        assert set(entry.keys()) - {"reauthored_tests"} == expected_keys
    assert as_dict["attempts"][0]["number"] == 1
    assert as_dict["attempts"][1]["number"] == 2
    assert as_dict["attempts"][0]["transcript_sha256"] is None
    assert as_dict["attempts"][1]["transcript_sha256"] == "sha256:t2"