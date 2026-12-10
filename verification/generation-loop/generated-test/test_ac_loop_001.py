# hotdocs-criterion: sha256:cf4a80b5cedb13b810177231f0a8706a7c9953393abdf49528c315c02229e239
import json
from pathlib import Path

import pytest

import generation_loop


COMPONENT_ID = "comp-widget"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    try:\n"
    "        with open(LOG, encoding='utf-8') as f:\n"
    "            lines = f.read().splitlines()\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "    return sum(1 for l in lines if l.strip() and json.loads(l)['call'] == name)\n"
    "\n"
)

GENERATION_RESULT_BUILDER = (
    "def _result(bundle, model, retry_feedback, mode):\n"
    "    n = _count(mode)\n"
    "    spec = RESULTS[min(n, len(RESULTS) - 1)]\n"
    "    return {\n"
    "        'component_id': 'comp-widget',\n"
    "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
    "        'model': model,\n"
    "        'prompt_version': 'v12',\n"
    "        'cache_hit': False,\n"
    "        'files': {},\n"
    "        'model_call_error': spec.get('model_call_error'),\n"
    "        'refused': spec.get('refused'),\n"
    "        'retry_feedback': retry_feedback,\n"
    "        'mode': 'single' if mode == 'generate' else 'agentic',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "\n"
)

GENERATOR_BODY = (
    "GATE_VERSION = 'generator@3.2.0'\n"
    "PROMPT_VERSION = 'v12'\n"
    "\n"
    "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
    "    result = _result(bundle, model, retry_feedback, 'generate')\n"
    "    _log({'call': 'generate', 'model': model, 'feedback': retry_feedback})\n"
    "    return result\n"
    "\n"
    "def commit_cache(result, repo_root=None):\n"
    "    _log({'call': 'commit_cache'})\n"
    "    return None\n"
)

AGENTIC_BODY = (
    "AGENT_PROMPT_VERSION = 'agent-v2'\n"
    "CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
    "\n"
    "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
    "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
    "                     wall_seconds=1800.0, claude_command='claude'):\n"
    "    result = _result(bundle, model, retry_feedback, 'generate_agentic')\n"
    "    _log({'call': 'generate_agentic', 'model': model, 'feedback': retry_feedback})\n"
    "    return result\n"
)

SURFACE_BODY = (
    "GATE_VERSION = 'surface-checker@1.2.0'\n"
    "\n"
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    _log({'call': 'check_surface', 'component_id': component_id})\n"
    "    return {'ok': True, 'findings': []}\n"
)

VERIFIER_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log({'call': 'verify', 'component_id': component_id})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'mutation_score': None,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': None,\n"
    "        'mutation_mutants': None,\n"
    "        'mutation_killed': None,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
)

TEST_AUTHOR_BODY = (
    "GATE_VERSION = 'generated_test@3.0.0'\n"
    "\n"
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    _log({'call': 'author_test'})\n"
    "    return {\n"
    "        'component_id': 'comp-widget',\n"
    "        'criterion_id': 'AC-WIDGET-001',\n"
    "        'model': model,\n"
    "        'seed': seed,\n"
    "        'prompt_version': 'v1',\n"
    "        'cache_hit': False,\n"
    "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py',\n"
    "                 'content': 'def test_x():\\n    assert True\\n'},\n"
    "        'model_call_error': None,\n"
    "        'repair_attempts': 0,\n"
    "        'probe_findings': [],\n"
    "    }\n"
)

LLM_ENDPOINT_BODY = (
    "DEFAULT_TIMEOUT_SECONDS = 600\n"
    "\n"
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    _log({'call': 'complete'})\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
)

LLM_VISION_BODY = (
    "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
    "MAX_IMAGES = 8\n"
    "MAX_IMAGE_BYTES = 5000000\n"
    "\n"
    "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
    "                         claude_command='claude', backend=None):\n"
    "    _log({'call': 'complete_with_images'})\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
)


def build_repo(tmp_path, results):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    header = "LOG = " + repr(str(log)) + "\n" + "RESULTS = " + repr(results) + "\n"
    modules = {
        ("generator", "generator"): PRELUDE + GENERATION_RESULT_BUILDER + GENERATOR_BODY,
        ("agentic-generator", "agentic_generator"): PRELUDE + GENERATION_RESULT_BUILDER + AGENTIC_BODY,
        ("surface-checker", "surface_checker"): PRELUDE + SURFACE_BODY,
        ("verifier-orchestrator", "verifier_orchestrator"): PRELUDE + VERIFIER_BODY,
        ("test-author", "test_author"): PRELUDE + TEST_AUTHOR_BODY,
        ("llm-endpoint", "llm_endpoint"): PRELUDE + LLM_ENDPOINT_BODY,
        ("llm-vision", "llm_vision"): PRELUDE + LLM_VISION_BODY,
    }
    for (slug, module_name), body in modules.items():
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module_name + ".py")).write_text(header + body, encoding="utf-8")
    return repo_root, log


def read_calls(log):
    if not log.exists():
        return []
    return [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]


def calls_named(log, name):
    return [c for c in read_calls(log) if c["call"] == name]


def test_retried_then_not_retried_error(tmp_path):
    results = [
        {"model_call_error": {"category": "truncated_response", "message": "cut off"}},
        {"model_call_error": {"category": "rate_limit", "message": "429 from backend"}},
    ]
    repo_root, log = build_repo(tmp_path, results)
    bundle = {"component_id": COMPONENT_ID}

    result = generation_loop.run_attempts(COMPONENT_ID, bundle, repo_root, "m")

    assert len(calls_named(log, "generate")) == 2
    attempts = field(result, "attempts")
    assert len(attempts) == 2
    assert [field(a, "outcome") for a in attempts] == ["generation_failed", "generation_failed"]
    assert [field(a, "error_category") for a in attempts] == ["truncated_response", "rate_limit"]
    assert field(result, "stop_reason") == "not_retried"
    assert calls_named(log, "check_surface") == []
    assert calls_named(log, "verify") == []


def test_refused_ends_loop_at_once(tmp_path):
    results = [{"refused": "sealed-component"}]
    repo_root, log = build_repo(tmp_path, results)
    bundle = {"component_id": COMPONENT_ID}

    result = generation_loop.run_attempts(COMPONENT_ID, bundle, repo_root, "m", max_attempts=3)

    assert len(calls_named(log, "generate")) == 1
    attempts = field(result, "attempts")
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "refused"
    assert field(result, "stop_reason") == "refused"


@pytest.mark.parametrize(
    "kwargs",
    [{"mode": "turbo"}, {"max_attempts": 0}],
    ids=["mode-turbo", "max-attempts-0"],
)
def test_invalid_arguments_raise_before_any_call(tmp_path, kwargs):
    results = [{"model_call_error": {"category": "rate_limit", "message": "429 from backend"}}]
    repo_root, log = build_repo(tmp_path, results)
    bundle = {"component_id": COMPONENT_ID}

    with pytest.raises(ValueError):
        generation_loop.run_attempts(COMPONENT_ID, bundle, repo_root, "m", **kwargs)

    assert read_calls(log) == []