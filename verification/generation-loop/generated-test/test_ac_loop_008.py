# hotdocs-criterion: sha256:69386bb85147897ea07c5cc2bba608c691c437d22de4b7f71a0155332ddfeb95
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _gen_result(files, model_call_error):
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "m",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": files,
        "model_call_error": model_call_error,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _write(path, source):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def _logger_prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(name, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps({'call': name, 'args': {k: repr(v) for k, v in kwargs.items()}}) + '\\n')\n"
        "def _count(name):\n"
        "    try:\n"
        "        with open(LOG, encoding='utf-8') as fh:\n"
        "            return sum(1 for line in fh if line.strip() and json.loads(line)['call'] == name)\n"
        "    except FileNotFoundError:\n"
        "        return 0\n"
    )


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_ac_loop_008(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    prelude = _logger_prelude(log_path)

    results = [
        _gen_result({}, {"category": "missing_asset", "message": "asset missing"}),
        _gen_result({}, {"category": "malformed_layout", "message": "bad layout"}),
        _gen_result({"widget.py": "X = 1"}, None),
    ]

    generator_src = (
        prelude
        + "RESULTS = " + repr(results) + "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    n = _count('generate')\n"
        "    _log('generate', model=model, retry_feedback=retry_feedback)\n"
        "    r = dict(RESULTS[min(n, len(RESULTS) - 1)])\n"
        "    r['retry_feedback'] = retry_feedback\n"
        "    return r\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache')\n"
        "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    agentic_src = (
        prelude
        + "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log('generate_agentic')\n"
        "    raise AssertionError('agentic generator must not be called in single mode')\n"
    )
    _write(repo_root / "gen" / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        prelude
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface', component_id=component_id)\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verify_src = (
        prelude
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [\n"
        "            {'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001', 'kind': 'compiled', 'result': 'pass'}\n"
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
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    test_author_src = (
        prelude
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log('author_test')\n"
        "    return {\n"
        "        'component_id': 'comp-widget', 'criterion_id': 'AC-WIDGET-001', 'model': model,\n"
        "        'seed': seed, 'prompt_version': 'v1', 'cache_hit': False,\n"
        "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py', 'content': ''},\n"
        "        'model_call_error': None, 'repair_attempts': 0, 'probe_findings': [],\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", test_author_src)

    endpoint_src = (
        prelude
        + "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log('complete')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        prelude
        + "def complete_with_images(prompt, images, model, *, repo_root=None, claude_command='claude', backend=None):\n"
        "    _log('complete_with_images')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)

    bundle = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64, "hint_code": None}

    result = generation_loop.run_attempts("comp-widget", bundle, repo_root, "m", max_attempts=3)

    calls = _read_log(log_path)
    generate_calls = [c for c in calls if c["call"] == "generate"]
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