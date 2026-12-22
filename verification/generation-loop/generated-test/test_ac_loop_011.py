# hotdocs-criterion: sha256:b4d112db10621ec61495a56a0d68952fe1c24a57552c03e19f00645965130f6f
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_helper(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'fn': name}) + '\\n')\n"
    )


def _generator_source(log_path):
    return (
        _log_helper(log_path)
        + "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generate')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': " + repr({"widget.py": "X = 1"}) + ",\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache')\n"
        "    return None\n"
        "def check_write_allowed(bundle, repo_root=None):\n"
        "    return None\n"
        "def render_prompt_sections(bundle, retry_feedback=None):\n"
        "    return []\n"
        "def write_files(component_id, files, repo_root=None):\n"
        "    return None\n"
        "def check_assets(component_id, files, repo_root=None):\n"
        "    return (None, [])\n"
        "def check_asset_environment(component_id, repo_root=None):\n"
        "    return (None, [])\n"
    )


def _agentic_source(log_path):
    return (
        _log_helper(log_path)
        + "AGENT_PROMPT_VERSION = 'agent-v2'\n"
        "CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log('generate_agentic')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'agent-v2',\n"
        "        'cache_hit': False,\n"
        "        'files': " + repr({"widget.py": "X = 1"}) + ",\n"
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


def _surface_source(log_path):
    return (
        _log_helper(log_path)
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface')\n"
        "    return {'ok': True, 'findings': []}\n"
    )


def _verifier_source(log_path, criteria, mutation_score, mutation_error):
    return (
        _log_helper(log_path)
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': " + repr(criteria) + ",\n"
        "        'requirement_results': {},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': " + repr(mutation_score) + ",\n"
        "        'mutation_error': " + repr(mutation_error) + ",\n"
        "        'mutation_threshold': " + repr(0.8) + ",\n"
        "        'mutation_mutants': None,\n"
        "        'mutation_killed': None,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'fail',\n"
        "    }\n"
    )


def _test_author_source(log_path):
    return (
        _log_helper(log_path)
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log('author_test')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'criterion_id': 'AC-W-001',\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_ac_w_001.py', 'content': ''},\n"
        "        'model_call_error': None,\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _llm_endpoint_source(log_path):
    return (
        _log_helper(log_path)
        + "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log('complete')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
    )


def _llm_vision_source(log_path):
    return (
        _log_helper(log_path)
        + "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log('complete_with_images')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )


def _setup(tmp_path, criteria, mutation_score, mutation_error):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    gen = repo_root / "gen"
    _write(gen / "generator" / "generator.py", _generator_source(log_path))
    _write(gen / "agentic-generator" / "agentic_generator.py", _agentic_source(log_path))
    _write(gen / "surface-checker" / "surface_checker.py", _surface_source(log_path))
    _write(
        gen / "verifier-orchestrator" / "verifier_orchestrator.py",
        _verifier_source(log_path, criteria, mutation_score, mutation_error),
    )
    _write(gen / "test-author" / "test_author.py", _test_author_source(log_path))
    _write(gen / "llm-endpoint" / "llm_endpoint.py", _llm_endpoint_source(log_path))
    _write(gen / "llm-vision" / "llm_vision.py", _llm_vision_source(log_path))
    return repo_root, log_path


def _calls(log_path):
    if not log_path.exists():
        return []
    return [
        json.loads(line)["fn"]
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _run(repo_root):
    bundle = {"component_id": "comp-widget"}
    return generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )


def test_mutation_only_failure_stops_at_once(tmp_path):
    repo_root, log_path = _setup(
        tmp_path,
        [{"covers": "R-W-1", "result": "pass"}],
        0.6,
        None,
    )
    result = _run(repo_root)
    calls = _calls(log_path)

    assert calls.count("generate") == 1
    assert calls.count("verify") == 1
    assert calls.count("commit_cache") == 0

    attempts = field(result, "attempts")
    assert len(attempts) == 1
    attempt = attempts[0]
    assert field(attempt, "outcome") == "verification_failed"
    assert field(attempt, "failed_requirements") == []
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "mutation"


def test_failed_criterion_is_not_mutation_only(tmp_path):
    repo_root, log_path = _setup(
        tmp_path,
        [{"covers": "R-W-1", "result": "fail", "failure_origin": "implementation"}],
        0.6,
        None,
    )
    result = _run(repo_root)
    calls = _calls(log_path)

    assert calls.count("generate") == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_mutation_error_is_not_mutation_only(tmp_path):
    repo_root, log_path = _setup(
        tmp_path,
        [{"covers": "R-W-1", "result": "pass"}],
        None,
        "mutation baseline failed in the sandbox",
    )
    result = _run(repo_root)
    calls = _calls(log_path)

    assert calls.count("generate") == 3
    assert field(result, "stop_reason") == "max_attempts"