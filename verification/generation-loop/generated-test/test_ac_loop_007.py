# hotdocs-criterion: sha256:6c86f516c2ea4e0fad472a848eee36785ff8ac0ef947555421865453b3e37b95
import hashlib
import json
from pathlib import Path

import generation_loop


COMPONENT_ID = "comp-widget"
SLUG = "widget"
CRITERION = {
    "id": "AC-W-1",
    "kind": "generated-test",
    "result": "fail",
    "failure_origin": "implementation",
    "covers": "R-W-1",
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_helper_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


def _generator_source(log_path):
    return (
        _log_helper_source(log_path)
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log({'call': 'generate', 'retry_feedback': retry_feedback})\n"
        "    return {\n"
        "        'component_id': " + repr(COMPONENT_ID) + ",\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'VALUE = 1\\n'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'call': 'commit_cache'})\n"
        "    return None\n"
    )


def _surface_source(log_path):
    return (
        _log_helper_source(log_path)
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'call': 'check_surface', 'component_id': component_id})\n"
        "    return {'ok': True, 'findings': []}\n"
    )


def _verifier_source(log_path, test_file, rewrite):
    return (
        _log_helper_source(log_path)
        + "import os\n"
        "TEST_FILE = " + repr(str(test_file)) + "\n"
        "REWRITE = " + repr(bool(rewrite)) + "\n"
        "CRITERION = " + repr(CRITERION) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@4.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify', 'component_id': component_id,\n"
        "          'test_file_exists': os.path.exists(TEST_FILE)})\n"
        "    if REWRITE:\n"
        "        with open(LOG, 'r', encoding='utf-8') as f:\n"
        "            n = len(f.read().splitlines())\n"
        "        os.makedirs(os.path.dirname(TEST_FILE), exist_ok=True)\n"
        "        with open(TEST_FILE, 'w', encoding='utf-8') as f:\n"
        "            f.write('x = ' + str(n + 100) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [dict(CRITERION)],\n"
        "        'requirement_results': {'R-W-1': 'fail'},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': None,\n"
        "        'mutation_error': None,\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'fail',\n"
        "    }\n"
    )


def _test_author_source(log_path):
    return (
        _log_helper_source(log_path)
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log({'call': 'author_test'})\n"
        "    return {\n"
        "        'component_id': bundle['component_id'],\n"
        "        'criterion_id': bundle['criterion_id'],\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': None,\n"
        "        'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _llm_endpoint_source(log_path):
    return (
        _log_helper_source(log_path)
        + "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'call': 'complete'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
    )


def _llm_vision_source(log_path):
    return (
        _log_helper_source(log_path)
        + "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log({'call': 'complete_with_images'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )


def _build_repo(tmp_path, rewrite):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    test_file = repo_root / "verification" / SLUG / "generated-test" / "test_ac_w_1.py"
    _write(test_file, "x = 1")

    gen = repo_root / "gen"
    _write(gen / "generator" / "generator.py", _generator_source(log_path))
    _write(gen / "surface-checker" / "surface_checker.py", _surface_source(log_path))
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        _verifier_source(log_path, test_file, rewrite),
    )
    _write(gen / "test-author" / "test_author.py", _test_author_source(log_path))
    _write(gen / "llm-endpoint" / "llm_endpoint.py", _llm_endpoint_source(log_path))
    _write(gen / "llm-vision" / "llm_vision.py", _llm_vision_source(log_path))
    return repo_root, log_path, test_file


def _calls(log_path):
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _run(repo_root, max_attempts):
    bundle = {"component_id": COMPONENT_ID, "spec_bundle_hash": "sha256:" + "0" * 64}
    return generation_loop.run_attempts(
        COMPONENT_ID,
        bundle,
        repo_root,
        "mock-model",
        max_attempts=max_attempts,
    )


def test_unchanged_test_file_is_deleted_once_before_third_attempt(tmp_path):
    repo_root, log_path, test_file = _build_repo(tmp_path, rewrite=False)

    result = _run(repo_root, 3)

    attempts = field(result, "attempts")
    assert len(attempts) == 3
    for a in attempts:
        assert field(a, "outcome") == "verification_failed"
    assert [field(a, "reauthored_tests") for a in attempts] == [[], ["AC-W-1"], []]
    assert not test_file.exists()

    verify_calls = [c for c in _calls(log_path) if c["call"] == "verify"]
    assert len(verify_calls) == 3
    assert verify_calls[0]["test_file_exists"] is True
    assert verify_calls[1]["test_file_exists"] is True
    assert verify_calls[2]["test_file_exists"] is False


def test_changing_test_file_is_never_deleted(tmp_path):
    repo_root, log_path, test_file = _build_repo(tmp_path, rewrite=True)

    result = _run(repo_root, 3)

    attempts = field(result, "attempts")
    assert len(attempts) == 3
    for a in attempts:
        assert field(a, "reauthored_tests") == []
    assert test_file.exists()

    verify_calls = [c for c in _calls(log_path) if c["call"] == "verify"]
    assert len(verify_calls) == 3


def test_no_deletion_when_no_attempt_follows(tmp_path):
    repo_root, log_path, test_file = _build_repo(tmp_path, rewrite=False)
    before = hashlib.sha256(test_file.read_bytes()).hexdigest()

    result = _run(repo_root, 2)

    attempts = field(result, "attempts")
    assert len(attempts) == 2
    for a in attempts:
        assert field(a, "reauthored_tests") == []
    assert test_file.exists()
    assert hashlib.sha256(test_file.read_bytes()).hexdigest() == before