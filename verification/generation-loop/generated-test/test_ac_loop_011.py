# hotdocs-criterion: sha256:345201b6a25d07246729e375a4bb1bf962a85ac30f55880a79dac53c585d2c43
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_fn_source(log_path):
    return (
        "import json\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
    )


def _make_repo(tmp_path, criteria, mutation_score, mutation_error, mutation_threshold):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    gen = repo_root / "gen"

    generator_src = (
        _log_fn_source(log_path)
        + "GATE_VERSION = 'generator@3.2.0'\n"
        "PROMPT_VERSION = 'v12'\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log({'fn': 'generate', 'model': model, 'feedback': retry_feedback})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': PROMPT_VERSION,\n"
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
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'fn': 'commit_cache'})\n"
        "    return None\n"
    )
    _write(gen / "generator" / "generator.py", generator_src)

    agentic_src = (
        _log_fn_source(log_path)
        + "AGENT_PROMPT_VERSION = 'agent-v2'\n"
        "CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log({'fn': 'generate_agentic'})\n"
        "    raise RuntimeError('agentic generation not expected in single mode')\n"
    )
    _write(gen / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        _log_fn_source(log_path)
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'fn': 'check_surface', 'component_id': component_id})\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(gen / "surface-checker" / "surface_checker.py", surface_src)

    if mutation_score is None:
        mutants = None
        killed = None
    else:
        mutants = 10
        killed = int(round(mutation_score * 10))

    verifier_src = (
        _log_fn_source(log_path)
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "CRITERIA = " + repr(criteria) + "\n"
        "MUTATION_SCORE = " + repr(mutation_score) + "\n"
        "MUTATION_ERROR = " + repr(mutation_error) + "\n"
        "MUTATION_THRESHOLD = " + repr(mutation_threshold) + "\n"
        "MUTATION_MUTANTS = " + repr(mutants) + "\n"
        "MUTATION_KILLED = " + repr(killed) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'fn': 'verify', 'component_id': component_id})\n"
        "    criteria = [dict(c) for c in CRITERIA]\n"
        "    requirement_results = {}\n"
        "    for c in criteria:\n"
        "        requirement_results[c['covers']] = c['result']\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': criteria,\n"
        "        'requirement_results': requirement_results,\n"
        "        'interface_drift': False,\n"
        "        'mutation_score': MUTATION_SCORE,\n"
        "        'mutation_error': MUTATION_ERROR,\n"
        "        'mutation_threshold': MUTATION_THRESHOLD,\n"
        "        'mutation_mutants': MUTATION_MUTANTS,\n"
        "        'mutation_killed': MUTATION_KILLED,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'fail',\n"
        "    }\n"
    )
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    test_author_src = (
        _log_fn_source(log_path)
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log({'fn': 'author_test'})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'criterion_id': 'AC-W-001',\n"
        "        'model': model,\n"
        "        'seed': seed,\n"
        "        'prompt_version': 'v1',\n"
        "        'cache_hit': False,\n"
        "        'file': None,\n"
        "        'model_call_error': {'category': 'network', 'message': 'not expected'},\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )
    _write(gen / "test-author" / "test_author.py", test_author_src)

    endpoint_src = (
        _log_fn_source(log_path)
        + "DEFAULT_TIMEOUT_SECONDS = 600\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'fn': 'complete'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n"
    )
    _write(gen / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        _log_fn_source(log_path)
        + "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
        "MAX_IMAGES = 8\n"
        "MAX_IMAGE_BYTES = 5000000\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log({'fn': 'complete_with_images'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(gen / "llm-vision" / "llm_vision.py", vision_src)

    return repo_root, log_path


def _calls(log_path, fn):
    out = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        if entry.get("fn") == fn:
            out.append(entry)
    return out


def _run(repo_root):
    bundle = {"component_id": "comp-widget"}
    return generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )


def test_mutation_only_failure_stops_at_once(tmp_path):
    repo_root, log_path = _make_repo(
        tmp_path,
        criteria=[{"covers": "R-W-1", "result": "pass"}],
        mutation_score=0.6,
        mutation_error=None,
        mutation_threshold=0.8,
    )
    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 1
    assert len(_calls(log_path, "verify")) == 1
    attempts = field(result, "attempts")
    assert len(attempts) == 1
    only = attempts[0]
    assert field(only, "outcome") == "verification_failed"
    assert list(field(only, "failed_requirements")) == []
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "mutation"
    assert _calls(log_path, "commit_cache") == []


def test_implementation_failure_retries_to_max_attempts(tmp_path):
    repo_root, log_path = _make_repo(
        tmp_path,
        criteria=[{"covers": "R-W-1", "result": "fail", "failure_origin": "implementation"}],
        mutation_score=0.6,
        mutation_error=None,
        mutation_threshold=0.8,
    )
    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_mutation_error_retries_to_max_attempts(tmp_path):
    repo_root, log_path = _make_repo(
        tmp_path,
        criteria=[{"covers": "R-W-1", "result": "pass"}],
        mutation_score=None,
        mutation_error="mutation baseline failed in the sandbox",
        mutation_threshold=0.8,
    )
    result = _run(repo_root)

    assert len(_calls(log_path, "generate")) == 3
    assert field(result, "stop_reason") == "max_attempts"