# hotdocs-criterion: sha256:a7e7cb72310aac5e0e251d13958e4e57058291187fc2ffa7654167e09a874c6d
# Tests for AC-LOOP-012 (covers R-LOOP-004): a verification_failed attempt that
# repeats the previous one's failing criteria, each with the same
# failure_detail, ends the loop with stop_reason "repeated_failure".
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPERS = (
    "import json\n"
    "from pathlib import Path\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(entry, default=str) + '\\n')\n"
    "\n"
    "def _count(fn):\n"
    "    p = Path(LOG_PATH)\n"
    "    if not p.is_file():\n"
    "        return 0\n"
    "    n = 0\n"
    "    for line in p.read_text(encoding='utf-8').splitlines():\n"
    "        if line.strip() and json.loads(line).get('fn') == fn:\n"
    "            n += 1\n"
    "    return n\n"
    "\n"
)


def _header(log_path, config):
    return (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "CONFIG = " + repr(config) + "\n"
        + LOG_HELPERS
    )


def _generator_source(log_path, config):
    return _header(log_path, config) + (
        "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log({'fn': 'generate', 'model': model, 'retry_feedback': retry_feedback})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:0',\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'X = 1'},\n"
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
        "    _log({'fn': 'commit_cache'})\n"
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


def _agentic_source(log_path, config):
    return _header(log_path, config) + (
        "AGENT_PROMPT_VERSION = 'agent-v2'\n"
        "CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
        "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log({'fn': 'generate_agentic'})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:0',\n"
        "        'model': model,\n"
        "        'prompt_version': 'agent-v2',\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'X = 1'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'agentic',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
    )


def _surface_source(log_path, config):
    return _header(log_path, config) + (
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    n = _count('check_surface') + 1\n"
        "    _log({'fn': 'check_surface', 'component_id': component_id, 'call': n})\n"
        "    if CONFIG.get('surface_fail_on') == n:\n"
        "        return {'ok': False, 'findings': [\n"
        "            {'kind': 'import_error', 'message': 'widget failed to import'}]}\n"
        "    return {'ok': True, 'findings': []}\n"
    )


def _verifier_source(log_path, config):
    return _header(log_path, config) + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    n = _count('verify')\n"
        "    _log({'fn': 'verify', 'component_id': component_id, 'call': n + 1})\n"
        "    criterion = {\n"
        "        'id': 'AC-W-1',\n"
        "        'covers': 'R-W-1',\n"
        "        'kind': 'generated-test',\n"
        "        'result': 'fail',\n"
        "        'failure_origin': 'implementation',\n"
        "    }\n"
        "    if CONFIG.get('include_detail', True):\n"
        "        actuals = CONFIG.get('actuals')\n"
        "        actual = actuals[n] if actuals else 'attribute'\n"
        "        criterion['failure_detail'] = {\n"
        "            'message': 'kind differs',\n"
        "            'expected': 'value_conflict',\n"
        "            'actual': actual,\n"
        "        }\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [criterion],\n"
        "        'requirement_results': {'R-W-1': 'fail'},\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': 1.0,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 10,\n"
        "        'mutation_killed': 10,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'fail',\n"
        "    }\n"
    )


def _test_author_source(log_path, config):
    return _header(log_path, config) + (
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log({'fn': 'author_test'})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'criterion_id': 'AC-W-1',\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_ac_w_1.py',\n"
        "                 'content': 'def test_x():\\n    pass\\n'},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _llm_endpoint_source(log_path, config):
    return _header(log_path, config) + (
        "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'fn': 'complete'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in',\n"
        "            'model_call_error': None}\n"
    )


def _llm_vision_source(log_path, config):
    return _header(log_path, config) + (
        "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log({'fn': 'complete_with_images'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected',\n"
        "            'model_call_error': None}\n"
    )


def _build_repo(tmp_path, config):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "calls.log"
    stand_ins = [
        ("generator", "generator", _generator_source),
        ("agentic-generator", "agentic_generator", _agentic_source),
        ("surface-checker", "surface_checker", _surface_source),
        ("verifier-orchestrator", "verifier_orchestrator", _verifier_source),
        ("test-author", "test_author", _test_author_source),
        ("llm-endpoint", "llm_endpoint", _llm_endpoint_source),
        ("llm-vision", "llm_vision", _llm_vision_source),
    ]
    for slug, module_name, make in stand_ins:
        d = repo_root / "gen" / slug
        d.mkdir(parents=True, exist_ok=True)
        (d / (module_name + ".py")).write_text(make(log_path, config), encoding="utf-8")
    return repo_root, log_path


def _calls(log_path, fn):
    if not log_path.is_file():
        return []
    out = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry.get("fn") == fn:
                out.append(entry)
    return out


def _run(repo_root):
    bundle = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:0"}
    return generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", mode="single", max_attempts=3
    )


def _outcomes(result):
    return [field(a, "outcome") for a in field(result, "attempts")]


def test_same_failure_twice_stops_with_repeated_failure(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, {"include_detail": True, "actuals": None})
    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 2
    assert len(_calls(log_path, "verify")) == 2
    assert _outcomes(result) == ["verification_failed", "verification_failed"]
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "repeated_failure"


def test_differing_failure_detail_runs_to_max_attempts(tmp_path):
    repo_root, log_path = _build_repo(
        tmp_path, {"include_detail": True, "actuals": ["a1", "a2", "a3"]}
    )
    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_absent_failure_detail_runs_to_max_attempts(tmp_path):
    repo_root, log_path = _build_repo(tmp_path, {"include_detail": False, "actuals": None})
    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_surface_failure_between_breaks_repetition(tmp_path):
    repo_root, log_path = _build_repo(
        tmp_path, {"include_detail": True, "actuals": None, "surface_fail_on": 2}
    )
    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 3
    assert _outcomes(result) == [
        "verification_failed",
        "surface_failed",
        "verification_failed",
    ]
    assert field(result, "stop_reason") == "max_attempts"