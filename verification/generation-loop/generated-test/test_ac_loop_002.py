# hotdocs-criterion: sha256:642448dffe68de2dcf2911c45b219f51fa6ebd1d6e709ea3cfd2c6681c5e8f25
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON_HEADER = (
    "import json\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(entry) + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    try:\n"
    "        with open(LOG, encoding='utf-8') as f:\n"
    "            return sum(1 for line in f if line.strip() and json.loads(line)['call'] == name)\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "\n"
)


def _write_stub(repo_root, slug, log_path, body):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    source = "LOG = " + repr(str(log_path)) + "\n" + COMMON_HEADER + body
    (d / (module_name + ".py")).write_text(source, encoding="utf-8")


GENERATOR_BODY = (
    "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
    "    _log({'call': 'generate', 'model': model, 'feedback': retry_feedback})\n"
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
    "\n"
    "def commit_cache(result, repo_root=None):\n"
    "    _log({'call': 'commit_cache'})\n"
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
    "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
    "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
    "                     wall_seconds=1800.0, claude_command='claude'):\n"
    "    _log({'call': 'generate_agentic'})\n"
    "    return {\n"
    "        'component_id': 'comp-widget',\n"
    "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
    "        'model': model,\n"
    "        'prompt_version': 'agent-v2',\n"
    "        'cache_hit': False,\n"
    "        'files': {},\n"
    "        'model_call_error': {'category': 'empty_response', 'message': 'stub'},\n"
    "        'refused': None,\n"
    "        'retry_feedback': retry_feedback,\n"
    "        'mode': 'agentic',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 0,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
)

SURFACE_BODY = (
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    n = _count('check_surface')\n"
    "    _log({'call': 'check_surface', 'component_id': component_id})\n"
    "    if n == 0:\n"
    "        return {'ok': False, 'findings': [\n"
    "            {'kind': 'import_error', 'message': 'widget failed to import'}]}\n"
    "    return {'ok': True, 'findings': []}\n"
)

VERIFIER_BODY = (
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log({'call': 'verify', 'component_id': component_id,\n"
    "          'judge_callable': callable(judge),\n"
    "          'test_author_callable': callable(test_author)})\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [\n"
    "            {'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
    "             'kind': 'compiled', 'result': 'pass'}\n"
    "        ],\n"
    "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
    "        'interface_drift': False,\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'overall': 'pass',\n"
    "    }\n"
)

TEST_AUTHOR_BODY = (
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
    "                 'content': ''},\n"
    "        'model_call_error': None,\n"
    "        'repair_attempts': 0,\n"
    "        'probe_findings': [],\n"
    "    }\n"
)

LLM_ENDPOINT_BODY = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    _log({'call': 'complete'})\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'stub',\n"
    "            'model_call_error': None}\n"
)

LLM_VISION_BODY = (
    "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
    "                         claude_command='claude', backend=None):\n"
    "    _log({'call': 'complete_with_images'})\n"
    "    return {'text': 'pass', 'model': model, 'backend': 'injected',\n"
    "            'model_call_error': None}\n"
)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_ac_loop_002(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _write_stub(repo_root, "generator", log_path, GENERATOR_BODY)
    _write_stub(repo_root, "agentic-generator", log_path, AGENTIC_BODY)
    _write_stub(repo_root, "surface-checker", log_path, SURFACE_BODY)
    _write_stub(repo_root, "verifier-orchestrator", log_path, VERIFIER_BODY)
    _write_stub(repo_root, "test-author", log_path, TEST_AUTHOR_BODY)
    _write_stub(repo_root, "llm-endpoint", log_path, LLM_ENDPOINT_BODY)
    _write_stub(repo_root, "llm-vision", log_path, LLM_VISION_BODY)

    bundle = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64,
              "hint_code": None}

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
    verify_calls = [c for c in calls if c["call"] == "verify"]
    assert len(verify_calls) == 1
    assert verify_calls[0]["judge_callable"] is True
    assert verify_calls[0]["test_author_callable"] is True