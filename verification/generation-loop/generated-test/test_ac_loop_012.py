# hotdocs-criterion: sha256:1b673e15a591aa752094c9957d925b40a626602724b319b173ef0bb912375d68
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON = (
    "import json\n"
    "\n"
    "def _log(rec):\n"
    "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps(rec, default=str) + '\\n')\n"
    "\n"
    "def _count(fn):\n"
    "    try:\n"
    "        with open(LOG, 'r', encoding='utf-8') as fh:\n"
    "            lines = [l for l in fh.read().splitlines() if l.strip()]\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "    return sum(1 for l in lines if json.loads(l).get('fn') == fn)\n"
    "\n"
)

GENERATOR_BODY = (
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
    "\n"
    "GATE_VERSION = 'generator@3.2.0'\n"
    "PROMPT_VERSION = 'v12'\n"
)

AGENTIC_BODY = (
    "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
    "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
    "                     wall_seconds=1800.0, claude_command='claude'):\n"
    "    _log({'fn': 'generate_agentic'})\n"
    "    return {\n"
    "        'component_id': 'comp-widget', 'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
    "        'model': model, 'prompt_version': 'agent-v2', 'cache_hit': False,\n"
    "        'files': {'widget.py': 'X = 1'}, 'model_call_error': None, 'refused': None,\n"
    "        'retry_feedback': retry_feedback, 'mode': 'agentic',\n"
    "        'transcript_sha256': None, 'turns': 1, 'tool_calls': 0, 'isolation': None,\n"
    "    }\n"
    "\n"
    "AGENT_PROMPT_VERSION = 'agent-v2'\n"
    "CONTAINER_ENGINES = ('/nonexistent/engine',)\n"
)

SURFACE_BODY = (
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    n = _count('check_surface') + 1\n"
    "    _log({'fn': 'check_surface', 'component_id': component_id, 'n': n})\n"
    "    if FAIL_ON is not None and n == FAIL_ON:\n"
    "        return {'ok': False, 'findings': [\n"
    "            {'kind': 'import_error', 'message': 'widget does not import'}]}\n"
    "    return {'ok': True, 'findings': []}\n"
    "\n"
    "GATE_VERSION = 'surface-checker@1.2.0'\n"
)

VERIFY_BODY = (
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    n = _count('verify') + 1\n"
    "    _log({'fn': 'verify', 'component_id': component_id, 'n': n})\n"
    "    crit = {'id': 'AC-W-1', 'covers': 'R-W-1', 'kind': 'generated-test',\n"
    "            'result': 'fail', 'failure_origin': 'implementation'}\n"
    "    if MODE == 'vary':\n"
    "        actual = 'a' + str(n)\n"
    "    else:\n"
    "        actual = 'attribute'\n"
    "    if MODE != 'nodetail':\n"
    "        crit['failure_detail'] = {'message': 'kind differs',\n"
    "                                  'expected': 'value_conflict', 'actual': actual}\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [crit],\n"
    "        'requirement_results': {'R-W-1': 'fail'},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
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
    "\n"
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
)

TEST_AUTHOR_BODY = (
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    _log({'fn': 'author_test'})\n"
    "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-W-1', 'model': model,\n"
    "            'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
    "            'file': None, 'model_call_error': {'category': 'network', 'message': 'stub'},\n"
    "            'repair_attempts': 0, 'probe_findings': []}\n"
    "\n"
    "GATE_VERSION = 'generated_test@3.0.0'\n"
)

LLM_ENDPOINT_BODY = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    _log({'fn': 'complete'})\n"
    "    return {'text': 'fail', 'model': model, 'backend': 'stub', 'model_call_error': None}\n"
)

LLM_VISION_BODY = (
    "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
    "                         claude_command='claude', backend=None):\n"
    "    _log({'fn': 'complete_with_images'})\n"
    "    return {'text': 'fail', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
)


def _write(repo_root, slug, header, body):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(header + COMMON + body, encoding="utf-8")


def _setup(tmp_path, verify_mode, surface_fail_on=None):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    base = "LOG = " + repr(str(log)) + "\n"
    _write(repo_root, "generator", base, GENERATOR_BODY)
    _write(repo_root, "agentic-generator", base, AGENTIC_BODY)
    _write(repo_root, "surface-checker",
           base + "FAIL_ON = " + repr(surface_fail_on) + "\n", SURFACE_BODY)
    _write(repo_root, "verifier-orchestrator",
           base + "MODE = " + repr(verify_mode) + "\n", VERIFY_BODY)
    _write(repo_root, "test-author", base, TEST_AUTHOR_BODY)
    _write(repo_root, "llm-endpoint", base, LLM_ENDPOINT_BODY)
    _write(repo_root, "llm-vision", base, LLM_VISION_BODY)
    return repo_root, log


def _calls(log, fn):
    if not log.exists():
        return 0
    lines = [l for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
    return sum(1 for l in lines if json.loads(l).get("fn") == fn)


def _run(repo_root):
    bundle = {"component_id": "comp-widget"}
    return generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", mode="single", max_attempts=3
    )


def _outcomes(result):
    return [field(a, "outcome") for a in field(result, "attempts")]


def test_same_failure_twice_stops_repeated_failure(tmp_path):
    repo_root, log = _setup(tmp_path, "same")
    result = _run(repo_root)
    assert _calls(log, "generate") == 2
    assert _calls(log, "verify") == 2
    assert _outcomes(result) == ["verification_failed", "verification_failed"]
    assert field(result, "passed") is False
    assert field(result, "stop_reason") == "repeated_failure"


def test_differing_failure_detail_runs_to_max_attempts(tmp_path):
    repo_root, log = _setup(tmp_path, "vary")
    result = _run(repo_root)
    assert _calls(log, "generate") == 3
    assert field(result, "stop_reason") == "max_attempts"
    assert field(result, "passed") is False


def test_absent_failure_detail_runs_to_max_attempts(tmp_path):
    repo_root, log = _setup(tmp_path, "nodetail")
    result = _run(repo_root)
    assert _calls(log, "generate") == 3
    assert field(result, "stop_reason") == "max_attempts"
    assert field(result, "passed") is False


def test_intervening_surface_failure_runs_to_max_attempts(tmp_path):
    repo_root, log = _setup(tmp_path, "same", surface_fail_on=2)
    result = _run(repo_root)
    assert _calls(log, "generate") == 3
    assert _outcomes(result) == [
        "verification_failed",
        "surface_failed",
        "verification_failed",
    ]
    assert field(result, "stop_reason") == "max_attempts"
    assert field(result, "passed") is False