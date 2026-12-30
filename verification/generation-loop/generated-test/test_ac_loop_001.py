# hotdocs-criterion: sha256:3c5a39de1d440b7df756e660aff042489e0f39c87266dc55db015dd0cc236a11
import json
from pathlib import Path

import pytest

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON_HEAD = (
    "import json\n"
    "\n"
    "def _log(name, args):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps({'fn': name, 'args': args}, default=str) + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    try:\n"
    "        with open(LOG, encoding='utf-8') as f:\n"
    "            lines = [l for l in f.read().splitlines() if l.strip()]\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "    return sum(1 for l in lines if json.loads(l)['fn'] == name)\n"
    "\n"
    "def _cid(bundle):\n"
    "    try:\n"
    "        return bundle['component_id']\n"
    "    except Exception:\n"
    "        return 'comp-widget'\n"
    "\n"
    "def _gen_result(bundle, model, feedback, spec):\n"
    "    base = {\n"
    "        'component_id': _cid(bundle),\n"
    "        'spec_bundle_hash': 'sha256:h',\n"
    "        'model': 'm',\n"
    "        'prompt_version': 'v1',\n"
    "        'cache_hit': False,\n"
    "        'files': {},\n"
    "        'model_call_error': None,\n"
    "        'refused': None,\n"
    "        'retry_feedback': feedback,\n"
    "        'mode': 'single',\n"
    "        'transcript_sha256': None,\n"
    "        'turns': 1,\n"
    "        'tool_calls': 0,\n"
    "        'isolation': None,\n"
    "    }\n"
    "    base.update(spec)\n"
    "    return base\n"
    "\n"
)


def _header(log, results):
    return "LOG = " + repr(str(log)) + "\nRESULTS = " + repr(results) + "\n" + COMMON_HEAD


GENERATOR_BODY = (
    "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
    "    n = _count('generate')\n"
    "    _log('generate', [model, retry_feedback])\n"
    "    spec = RESULTS[min(n, len(RESULTS) - 1)]\n"
    "    return _gen_result(bundle, model, retry_feedback, spec)\n"
    "\n"
    "def commit_cache(result, repo_root=None):\n"
    "    _log('commit_cache', [])\n"
    "    return None\n"
)

AGENTIC_BODY = (
    "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
    "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
    "                     wall_seconds=1800.0, claude_command='claude'):\n"
    "    n = _count('generate_agentic')\n"
    "    _log('generate_agentic', [model, retry_feedback])\n"
    "    spec = RESULTS[min(n, len(RESULTS) - 1)]\n"
    "    r = _gen_result(bundle, model, retry_feedback, spec)\n"
    "    r['mode'] = 'agentic'\n"
    "    return r\n"
)

SURFACE_BODY = (
    "def check_surface(component_id, repo_root, code_dir=None):\n"
    "    _log('check_surface', [component_id])\n"
    "    return {'ok': True, 'findings': []}\n"
)

VERIFIER_BODY = (
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    _log('verify', [component_id])\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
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
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
)

TEST_AUTHOR_BODY = (
    "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
    "    _log('author_test', [model, seed])\n"
    "    return {'component_id': 'comp-widget', 'criterion_id': 'AC-W-1', 'model': model,\n"
    "            'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
    "            'file': None, 'model_call_error': None, 'repair_attempts': 0,\n"
    "            'probe_findings': []}\n"
)

ENDPOINT_BODY = (
    "def complete(prompt, model, *, backend=None, **params):\n"
    "    _log('complete', [model])\n"
    "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
)

VISION_BODY = (
    "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
    "                         claude_command='claude', backend=None):\n"
    "    _log('complete_with_images', [model])\n"
    "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
)

STAND_INS = [
    ("generator", "generator", GENERATOR_BODY),
    ("agentic-generator", "agentic_generator", AGENTIC_BODY),
    ("surface-checker", "surface_checker", SURFACE_BODY),
    ("verifier-orchestrator", "verifier_orchestrator", VERIFIER_BODY),
    ("test-author", "test_author", TEST_AUTHOR_BODY),
    ("llm-endpoint", "llm_endpoint", ENDPOINT_BODY),
    ("llm-vision", "llm_vision", VISION_BODY),
]


def plant(tmp_path, results):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    for slug, module, body in STAND_INS:
        d = repo_root / "gen" / slug
        d.mkdir(parents=True)
        (d / (module + ".py")).write_text(_header(log, results) + body, encoding="utf-8")
    return repo_root, log


def calls(log):
    if not log.exists():
        return []
    return [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]


def names(log, fn):
    return [c for c in calls(log) if c["fn"] == fn]


def test_not_retried_category_ends_loop(tmp_path):
    results = [
        {"model_call_error": {"category": "truncated_response", "message": "m"}},
        {"model_call_error": {"category": "rate_limit", "message": "m"}},
    ]
    repo_root, log = plant(tmp_path, results)
    bundle = {"component_id": "comp-widget"}

    result = generation_loop.run_attempts("comp-widget", bundle, repo_root, "m")

    assert len(names(log, "generate")) == 2
    attempts = list(field(result, "attempts"))
    assert [field(a, "outcome") for a in attempts] == ["generation_failed", "generation_failed"]
    assert [field(a, "error_category") for a in attempts] == ["truncated_response", "rate_limit"]
    assert field(result, "stop_reason") == "not_retried"
    assert names(log, "check_surface") == []
    assert names(log, "verify") == []


def test_refused_ends_loop_at_once(tmp_path):
    results = [{"refused": "sealed-component"}]
    repo_root, log = plant(tmp_path, results)
    bundle = {"component_id": "comp-widget"}

    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )

    assert len(names(log, "generate")) == 1
    attempts = list(field(result, "attempts"))
    assert len(attempts) == 1
    assert field(attempts[0], "outcome") == "refused"
    assert field(result, "stop_reason") == "refused"


@pytest.mark.parametrize(
    "kwargs",
    [{"mode": "turbo"}, {"max_attempts": 0}],
    ids=["mode-turbo", "max-attempts-0"],
)
def test_invalid_arguments_raise_before_any_call(tmp_path, kwargs):
    results = [{"files": {"widget.py": "X = 1"}}]
    repo_root, log = plant(tmp_path, results)
    bundle = {"component_id": "comp-widget"}

    with pytest.raises(ValueError):
        generation_loop.run_attempts("comp-widget", bundle, repo_root, "m", **kwargs)

    assert calls(log) == []