# hotdocs-criterion: sha256:e11e7616837d1e2de1c1a5ac0277bba45bcc879ddc42755c3bc12f94d2289a12
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


LOG_HELPERS = (
    "import json\n"
    "\n"
    "def _log(rec):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(rec) + '\\n')\n"
    "\n"
    "def _count(fn):\n"
    "    try:\n"
    "        with open(LOG, encoding='utf-8') as f:\n"
    "            return sum(1 for line in f if line.strip() and json.loads(line)['fn'] == fn)\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "\n"
)


def _generator_source(log):
    return (
        "LOG = " + repr(str(log)) + "\n"
        + LOG_HELPERS
        + "def _result(model, feedback, files, err):\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': files,\n"
        "        'model_call_error': err,\n"
        "        'refused': None,\n"
        "        'retry_feedback': feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    n = _count('generate')\n"
        "    _log({'fn': 'generate', 'model': model, 'feedback': retry_feedback})\n"
        "    if n == 0:\n"
        "        return _result(model, retry_feedback, {}, {'category': 'missing_asset', 'message': 'asset missing'})\n"
        "    if n == 1:\n"
        "        return _result(model, retry_feedback, {}, {'category': 'malformed_layout', 'message': 'bad layout'})\n"
        "    return _result(model, retry_feedback, {'widget.py': 'X = 1'}, None)\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log({'fn': 'commit_cache'})\n"
    )


def _surface_source(log):
    return (
        "LOG = " + repr(str(log)) + "\n"
        + LOG_HELPERS
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'fn': 'check_surface', 'component_id': component_id})\n"
        "    return {'ok': True, 'findings': []}\n"
        "\n"
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
    )


def _verifier_source(log):
    return (
        "LOG = " + repr(str(log)) + "\n"
        + LOG_HELPERS
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'fn': 'verify', 'component_id': component_id})\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [\n"
        "            {'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001', 'kind': 'compiled', 'result': 'pass'},\n"
        "        ],\n"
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
    )


def _test_author_source(log):
    return (
        "LOG = " + repr(str(log)) + "\n"
        + LOG_HELPERS
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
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
        "        'file': None,\n"
        "        'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "        'repair_attempts': 0,\n"
        "        'probe_findings': [],\n"
        "    }\n"
    )


def _llm_endpoint_source(log):
    return (
        "LOG = " + repr(str(log)) + "\n"
        + LOG_HELPERS
        + "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'fn': 'complete'})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in', 'model_call_error': None}\n"
    )


def _read_log(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_loop_008_retried_categories_then_pass(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"

    _write(repo_root / "gen" / "generator" / "generator.py", _generator_source(log))
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", _surface_source(log))
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", _verifier_source(log))
    _write(repo_root / "gen" / "test-author" / "test_author.py", _test_author_source(log))
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", _llm_endpoint_source(log))

    assert "missing_asset" in generation_loop.RETRIED_CATEGORIES
    assert "malformed_layout" in generation_loop.RETRIED_CATEGORIES

    bundle = {"component_id": "comp-widget"}
    result = generation_loop.run_attempts("comp-widget", bundle, repo_root, "m", max_attempts=3)

    calls = _read_log(log)
    generate_calls = [c for c in calls if c["fn"] == "generate"]
    assert len(generate_calls) == 3

    attempts = field(result, "attempts")
    assert len(attempts) == 3
    assert [field(a, "outcome") for a in attempts] == [
        "generation_failed",
        "generation_failed",
        "passed",
    ]
    assert [field(a, "error_category") for a in attempts] == [
        "missing_asset",
        "malformed_layout",
        None,
    ]
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"