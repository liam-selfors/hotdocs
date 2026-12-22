# hotdocs-criterion: sha256:c5965eee8e756bdb07b2f3919cfc990a289f63fff5c278f353748b88fe4cc64b
"""AC-LOOP-004: the loop stops at the first pass or after max_attempts, and
commit_cache is called only on a single-mode pass with that attempt's result."""

import json
from pathlib import Path

import generation_loop


COMPONENT_ID = "comp-foo"
MODEL = "claude-sonnet-5"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _common(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


def _result_builder():
    return (
        "def _result(model, retry_feedback, n, mode, prompt_version):\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': prompt_version,\n"
        "        'cache_hit': False,\n"
        "        'files': {'foo.py': '# ' + mode + ' generation ' + str(n) + '\\n'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': mode,\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
    )


def _generator_src(log_path):
    return (
        _common(log_path)
        + _result_builder()
        + "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "_RESULTS = []\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    n = len(_RESULTS) + 1\n"
        "    r = _result(model, retry_feedback, n, 'single', PROMPT_VERSION)\n"
        "    _RESULTS.append(r)\n"
        "    _log({'fn': 'generate', 'n': n, 'feedback': retry_feedback})\n"
        "    return r\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    identity = None\n"
        "    for i, r in enumerate(_RESULTS):\n"
        "        if r is result:\n"
        "            identity = i + 1\n"
        "    files = result['files'] if isinstance(result, dict) else getattr(result, 'files')\n"
        "    _log({'fn': 'commit_cache', 'identity': identity, 'files': files})\n"
        "    return None\n"
        "\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    return None\n"
        "\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n"
    )


def _agentic_src(log_path):
    return (
        _common(log_path)
        + _result_builder()
        + "AGENT_PROMPT_VERSION = 'agent-v2'\n"
        "CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
        "_RESULTS = []\n"
        "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    n = len(_RESULTS) + 1\n"
        "    r = _result(model, retry_feedback, n, 'agentic', AGENT_PROMPT_VERSION)\n"
        "    _RESULTS.append(r)\n"
        "    _log({'fn': 'generate_agentic', 'n': n, 'feedback': retry_feedback})\n"
        "    return r\n"
    )


def _surface_src(log_path):
    return (
        _common(log_path)
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'fn': 'check_surface', 'component_id': component_id})\n"
        "    return {'ok': True, 'findings': []}\n"
    )


def _verifier_src(log_path, overall_sequence):
    return (
        _common(log_path)
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "SEQ = " + repr(list(overall_sequence)) + "\n"
        "_CALLS = [0]\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    i = _CALLS[0]\n"
        "    _CALLS[0] += 1\n"
        "    overall = SEQ[i] if i < len(SEQ) else SEQ[-1]\n"
        "    _log({'fn': 'verify', 'n': i + 1, 'overall': overall})\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [],\n"
        "        'requirement_results': {},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': 0.9,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 10,\n"
        "        'mutation_killed': 9,\n"
        "        'mutation_survivors': ['foo.py:1: a < b -> a >= b'],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': overall,\n"
        "    }\n"
    )


def _test_author_src(log_path):
    return (
        _common(log_path)
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log({'fn': 'author_test'})\n"
        "    return {\n"
        "        'component_id': 'comp-foo',\n"
        "        'criterion_id': 'AC-FOO-001',\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/foo/generated-test/test_ac_foo_001.py', 'content': 'def test_x():\\n    pass\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _llm_endpoint_src(log_path):
    return (
        _common(log_path)
        + "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'fn': 'complete'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
    )


def _llm_vision_src(log_path):
    return (
        _common(log_path)
        + "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None, claude_command='claude', backend=None):\n"
        "    _log({'fn': 'complete_with_images'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )


def _write(repo_root, slug, module, source):
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _setup(tmp_path, overall_sequence):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write(repo_root, "generator", "generator", _generator_src(log_path))
    _write(repo_root, "agentic-generator", "agentic_generator", _agentic_src(log_path))
    _write(repo_root, "surface-checker", "surface_checker", _surface_src(log_path))
    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator",
           _verifier_src(log_path, overall_sequence))
    _write(repo_root, "test-author", "test_author", _test_author_src(log_path))
    _write(repo_root, "llm-endpoint", "llm_endpoint", _llm_endpoint_src(log_path))
    _write(repo_root, "llm-vision", "llm_vision", _llm_vision_src(log_path))
    return repo_root, log_path


def _calls(log_path):
    if not Path(log_path).exists():
        return []
    return [json.loads(line) for line in
            Path(log_path).read_text(encoding="utf-8").splitlines() if line.strip()]


def _of(calls, fn):
    return [c for c in calls if c["fn"] == fn]


def test_always_failing_stops_after_max_attempts(tmp_path):
    repo_root, log_path = _setup(tmp_path, ["fail"])
    bundle = {"component_id": COMPONENT_ID}

    result = generation_loop.run_attempts(
        COMPONENT_ID, bundle, repo_root, MODEL, max_attempts=2)

    calls = _calls(log_path)
    assert len(_of(calls, "generate")) == 2
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "max_attempts"
    assert _of(calls, "commit_cache") == []
    assert len(field(result, "attempts")) == 2


def test_fail_then_pass_commits_second_result(tmp_path):
    repo_root, log_path = _setup(tmp_path, ["fail", "pass"])
    bundle = {"component_id": COMPONENT_ID}

    result = generation_loop.run_attempts(
        COMPONENT_ID, bundle, repo_root, MODEL, mode="single", max_attempts=3)

    calls = _calls(log_path)
    assert len(_of(calls, "generate")) == 2
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"

    commits = _of(calls, "commit_cache")
    assert len(commits) == 1
    # The very object the second generate call returned.
    assert commits[0]["identity"] == 2
    assert commits[0]["files"] == {"foo.py": "# single generation 2\n"}

    gen_result = field(result, "generation_result")
    assert field(gen_result, "files") == {"foo.py": "# single generation 2\n"}


def test_agentic_mode_never_calls_generate_or_commit_cache(tmp_path):
    repo_root, log_path = _setup(tmp_path, ["fail", "pass"])
    bundle = {"component_id": COMPONENT_ID}

    result = generation_loop.run_attempts(
        COMPONENT_ID, bundle, repo_root, MODEL, mode="agentic")

    calls = _calls(log_path)
    assert len(_of(calls, "generate_agentic")) == 2
    assert _of(calls, "generate") == []
    assert _of(calls, "commit_cache") == []
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"