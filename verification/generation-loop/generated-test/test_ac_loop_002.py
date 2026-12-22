# hotdocs-criterion: sha256:fdd451433439be6ab06746ff2b846bdc850eee0c0a6bc30692db6decfca3cfc5
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPERS = (
    "import json\n"
    "\n"
    "def _log(rec):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(rec))\n"
    "        f.write(chr(10))\n"
    "\n"
    "def _count(fn):\n"
    "    try:\n"
    "        with open(LOG, 'r', encoding='utf-8') as f:\n"
    "            lines = [l for l in f.read().splitlines() if l.strip()]\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "    return sum(1 for l in lines if json.loads(l).get('fn') == fn)\n"
    "\n"
)


def _write(repo_root, slug, module, body, log_path):
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPERS + body
    (d / (module + ".py")).write_text(src, encoding="utf-8")


GENERATOR_BODY = (
    "GATE_VERSION = 'generator@3.2.0'\n"
    "PROMPT_VERSION = 'v12'\n"
    "\n"
    "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
    "    _log({'fn': 'generate', 'model': model, 'retry_feedback': retry_feedback})\n"
    "    return {\n"
    "        'component_id': 'comp-widget',\n"
    "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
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

AGENTIC_BODY = (
    "AGENT_PROMPT_VERSION = 'agent-v2'\n"
    "CONTAINER_ENGINES = ('podman', 'docker')\n"
    "\n"
    "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
    "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
    "                     wall_seconds=1800.0, claude_command='claude'):\n"
    "    _log({'fn': 'generate_agentic'})\n"
    "    raise AssertionError('generate_agentic must not be called in single mode')\n"
)

SURFACE_BODY = (
    "GATE_VERSION = 'surface-checker@1.2.0'\n"
    "\n"
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    n = _count('check_surface')\n"
    "    _log({'fn': 'check_surface', 'component_id': component_id})\n"
    "    if n == 0:\n"
    "        return {'ok': False, 'findings': [{'kind': 'import_error', 'message': 'cannot import widget'}]}\n"
    "    return {'ok': True, 'findings': []}\n"
)

VERIFIER_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log({'fn': 'verify', 'component_id': component_id,\n"
    "          'judge_callable': callable(judge), 'test_author_callable': callable(test_author)})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [{'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001', 'kind': 'compiled', 'result': 'pass'}],\n"
    "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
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
    "def main(argv):\n"
    "    return 0\n"
)

TEST_AUTHOR_BODY = (
    "GATE_VERSION = 'generated_test@3.0.0'\n"
    "\n"
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    _log({'fn': 'author_test'})\n"
    "    return {\n"
    "        'component_id': 'comp-widget',\n"
    "        'criterion_id': 'AC-WIDGET-001',\n"
    "        'model': model,\n"
    "        'seed': seed,\n"
    "        'prompt_version': 'v1',\n"
    "        'cache_hit': False,\n"
    "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py', 'content': ''},\n"
    "        'model_call_error': None,\n"
    "        'repair_attempts': 0,\n"
    "        'probe_findings': [],\n"
    "    }\n"
)

LLM_ENDPOINT_BODY = (
    "DEFAULT_TIMEOUT_SECONDS = 600\n"
    "\n"
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    _log({'fn': 'complete'})\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n"
)

LLM_VISION_BODY = (
    "SUPPORTED_PROVIDERS = ('anthropic', 'openai', 'openai-compatible', 'claude-cli')\n"
    "MAX_IMAGES = 8\n"
    "MAX_IMAGE_BYTES = 5000000\n"
    "\n"
    "def complete_with_images(prompt, images, model, *, repo_root=None, claude_command='claude', backend=None):\n"
    "    _log({'fn': 'complete_with_images'})\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
)


def _read_log(log_path):
    if not Path(log_path).exists():
        return []
    return [json.loads(l) for l in Path(log_path).read_text(encoding="utf-8").splitlines() if l.strip()]


def test_ac_loop_002_surface_failed_then_passed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write(repo_root, "generator", "generator", GENERATOR_BODY, log_path)
    _write(repo_root, "agentic-generator", "agentic_generator", AGENTIC_BODY, log_path)
    _write(repo_root, "surface-checker", "surface_checker", SURFACE_BODY, log_path)
    _write(repo_root, "verifier-orchestrator", "verifier_orchestrator", VERIFIER_BODY, log_path)
    _write(repo_root, "test-author", "test_author", TEST_AUTHOR_BODY, log_path)
    _write(repo_root, "llm-endpoint", "llm_endpoint", LLM_ENDPOINT_BODY, log_path)
    _write(repo_root, "llm-vision", "llm_vision", LLM_VISION_BODY, log_path)

    bundle = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64}

    result = generation_loop.run_attempts("comp-widget", bundle, repo_root, "m")

    attempts = field(result, "attempts")
    assert len(attempts) == 2

    first, second = attempts[0], attempts[1]
    assert field(first, "outcome") == "surface_failed"
    assert field(first, "surface_ok") is False
    assert field(first, "overall") is None

    assert field(second, "outcome") == "passed"
    assert field(second, "surface_ok") is True
    assert field(second, "overall") == "pass"

    calls = _read_log(log_path)
    surface_calls = [c for c in calls if c["fn"] == "check_surface"]
    assert len(surface_calls) == 2

    verify_calls = [c for c in calls if c["fn"] == "verify"]
    assert len(verify_calls) == 1
    assert verify_calls[0]["judge_callable"] is True
    assert verify_calls[0]["test_author_callable"] is True