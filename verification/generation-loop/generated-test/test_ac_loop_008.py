# hotdocs-criterion: sha256:a633e43a336e4547b41238ad272384e659a7ebb8a81646c3ca61390ceb00eb2a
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
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry, default=repr) + '\\n')\n"
        "\n"
        "def _count(name):\n"
        "    try:\n"
        "        with open(LOG_PATH, encoding='utf-8') as fh:\n"
        "            lines = [l for l in fh.read().splitlines() if l.strip()]\n"
        "    except FileNotFoundError:\n"
        "        return 0\n"
        "    return sum(1 for l in lines if json.loads(l).get('call') == name)\n"
        "\n"
    )


def _build_stand_ins(repo_root, log_path):
    helper = _log_helper(log_path)

    results = [
        {"category": "missing_asset", "message": "asset missing"},
        {"category": "malformed_layout", "message": "layout malformed"},
        None,
    ]

    generator_src = (
        helper
        + "ERRORS = " + repr(results) + "\n"
        + "FILES = " + repr({"widget.py": "X = 1"}) + "\n"
        + "\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    index = _count('generate')\n"
        + "    _log({'call': 'generate', 'model': model, 'retry_feedback': retry_feedback,\n"
        + "          'repo_root': str(repo_root)})\n"
        + "    error = ERRORS[index] if index < len(ERRORS) else None\n"
        + "    files = {} if error is not None else dict(FILES)\n"
        + "    return {\n"
        + "        'component_id': 'comp-widget',\n"
        + "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        + "        'model': model,\n"
        + "        'prompt_version': 'v12',\n"
        + "        'cache_hit': False,\n"
        + "        'files': files,\n"
        + "        'model_call_error': dict(error) if error is not None else None,\n"
        + "        'refused': None,\n"
        + "        'retry_feedback': retry_feedback,\n"
        + "        'mode': 'single',\n"
        + "        'transcript_sha256': None,\n"
        + "        'turns': 1,\n"
        + "        'tool_calls': 0,\n"
        + "        'isolation': None,\n"
        + "    }\n"
        + "\n"
        + "def commit_cache(result, repo_root=None):\n"
        + "    _log({'call': 'commit_cache', 'repo_root': str(repo_root)})\n"
        + "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    agentic_src = (
        helper
        + "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        + "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        + "                     wall_seconds=1800.0, claude_command='claude'):\n"
        + "    _log({'call': 'generate_agentic', 'model': model})\n"
        + "    raise AssertionError('generate_agentic must not be called in single mode')\n"
    )
    _write(repo_root / "gen" / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        helper
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + "    _log({'call': 'check_surface', 'component_id': component_id})\n"
        + "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verify_src = (
        helper
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log({'call': 'verify', 'component_id': component_id})\n"
        + "    return {\n"
        + "        'component_id': component_id,\n"
        + "        'criteria': [\n"
        + "            {'id': 'AC-WIDGET-001', 'covers': 'R-WIDGET-001',\n"
        + "             'kind': 'generated-test', 'result': 'pass'},\n"
        + "        ],\n"
        + "        'requirement_results': {'R-WIDGET-001': 'pass'},\n"
        + "        'interface_drift': False,\n"
        + "        'mutation_score': 1.0,\n"
        + "        'mutation_error': None,\n"
        + "        'mutation_threshold': 0.8,\n"
        + "        'mutation_mutants': 1,\n"
        + "        'mutation_killed': 1,\n"
        + "        'mutation_survivors': [],\n"
        + "        'assets': [],\n"
        + "        'drivers': [],\n"
        + "        'overall': 'pass',\n"
        + "    }\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    author_src = (
        helper
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        + "    _log({'call': 'author_test', 'model': model})\n"
        + "    return {\n"
        + "        'component_id': 'comp-widget',\n"
        + "        'criterion_id': 'AC-WIDGET-001',\n"
        + "        'model': model,\n"
        + "        'seed': seed,\n"
        + "        'prompt_version': 'v1',\n"
        + "        'cache_hit': False,\n"
        + "        'file': {'path': 'verification/widget/generated-test/test_ac_widget_001.py',\n"
        + "                 'content': 'def test_x():\\n    assert True\\n'},\n"
        + "        'model_call_error': None,\n"
        + "        'repair_attempts': 0,\n"
        + "        'probe_findings': [],\n"
        + "    }\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        helper
        + "def complete(prompt, model, *, backend=None, **params):\n"
        + "    _log({'call': 'complete', 'model': model})\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'mock',\n"
        + "            'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        helper
        + "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        + "                         claude_command='claude', backend=None):\n"
        + "    _log({'call': 'complete_with_images', 'model': model})\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'injected',\n"
        + "            'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()
            if line.strip()]


def test_ac_loop_008_retried_generation_errors_then_pass(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _build_stand_ins(repo_root, log_path)

    bundle = {"component_id": "comp-widget", "spec_bundle_hash": "sha256:" + "0" * 64,
              "hint_code": None}

    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )

    calls = _read_log(log_path)
    generate_calls = [c for c in calls if c.get("call") == "generate"]
    assert len(generate_calls) == 3

    attempts = field(result, "attempts")
    assert len(attempts) == 3
    assert [field(a, "outcome") for a in attempts] == [
        "generation_failed", "generation_failed", "passed"
    ]
    assert [field(a, "error_category") for a in attempts] == [
        "missing_asset", "malformed_layout", None
    ]
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"