# hotdocs-criterion: sha256:4d4350afe58ca38d611a7b44e2ca787eca8174fc38d9a3ab561260d2e4b07460
import json
from pathlib import Path

import generation_loop


F1 = "run(a) is documented, but gen/widget/widget.py defines run(a, b)"
F2 = "run(a) is documented, but gen/widget/widget.py defines run(a, c)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_helper_source(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _count():\n"
        "    try:\n"
        "        with open(LOG, encoding='utf-8') as f:\n"
        "            return sum(1 for line in f if line.strip())\n"
        "    except FileNotFoundError:\n"
        "        return 0\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


def _build_repo(repo_root, logs_dir, verify_specs):
    gen = repo_root / "gen"

    generator_src = _log_helper_source(logs_dir / "generate.log") + (
        "COMMIT_LOG = " + repr(str(logs_dir / "commit_cache.log")) + "\n"
        "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log({'model': model, 'retry_feedback': retry_feedback,\n"
        "          'repo_root': str(repo_root)})\n"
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
        "    with open(COMMIT_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'repo_root': str(repo_root)}) + '\\n')\n"
    )
    _write(gen / "generator" / "generator.py", generator_src)

    surface_src = _log_helper_source(logs_dir / "check_surface.log") + (
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log({'component_id': component_id, 'repo_root': str(repo_root)})\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(gen / "surface-checker" / "surface_checker.py", surface_src)

    verify_src = _log_helper_source(logs_dir / "verify.log") + (
        "SPECS = " + repr(verify_specs) + "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    n = _count()\n"
        "    _log({'component_id': component_id, 'repo_root': str(repo_root)})\n"
        "    overall, findings, score = SPECS[min(n, len(SPECS) - 1)]\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{'id': 'AC-W-1', 'covers': 'R-W-1', 'result': 'pass'}],\n"
        "        'requirement_results': {'R-W-1': 'pass'},\n"
        "        'interface_drift': True,\n"
        "        'interface_drift_findings': list(findings),\n"
        "        'mutation_score': score,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': 0.8,\n"
        "        'mutation_mutants': 10,\n"
        "        'mutation_killed': int(round(score * 10)),\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': overall,\n"
        "    }\n"
    )
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    agentic_src = _log_helper_source(logs_dir / "generate_agentic.log") + (
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log({'model': model})\n"
        "    raise AssertionError('generate_agentic must not be called in single mode')\n"
    )
    _write(gen / "agentic-generator" / "agentic_generator.py", agentic_src)

    author_src = _log_helper_source(logs_dir / "author_test.log") + (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log({'model': model, 'seed': seed})\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'criterion_id': 'AC-W-1',\n"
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
    _write(gen / "test-author" / "test_author.py", author_src)

    endpoint_src = _log_helper_source(logs_dir / "complete.log") + (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'model': model})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'stand-in',\n"
        "            'model_call_error': None}\n"
    )
    _write(gen / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = _log_helper_source(logs_dir / "complete_with_images.log") + (
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log({'model': model})\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected',\n"
        "            'model_call_error': None}\n"
    )
    _write(gen / "llm-vision" / "llm_vision.py", vision_src)


def _count_lines(path):
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def _run(tmp_path, verify_specs):
    repo_root = tmp_path / "repo"
    logs_dir = tmp_path / "logs"
    repo_root.mkdir()
    logs_dir.mkdir()
    _build_repo(repo_root, logs_dir, verify_specs)
    bundle = {"component_id": "comp-widget"}
    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )
    return result, logs_dir


def test_same_drift_twice_stops_with_repeated_failure(tmp_path):
    result, logs_dir = _run(tmp_path, [("fail", [F1], 1.0)])
    assert _count_lines(logs_dir / "generate.log") == 2
    assert field(result, "stop_reason") == "repeated_failure"
    assert _count_lines(logs_dir / "commit_cache.log") == 0


def test_differing_drift_runs_to_max_attempts(tmp_path):
    result, logs_dir = _run(
        tmp_path,
        [("fail", [F1], 1.0), ("fail", [F2], 1.0), ("fail", [F1], 1.0)],
    )
    assert _count_lines(logs_dir / "generate.log") == 3
    assert field(result, "stop_reason") == "max_attempts"
    assert _count_lines(logs_dir / "commit_cache.log") == 0


def test_low_mutation_score_with_drift_does_not_stop_loop(tmp_path):
    result, logs_dir = _run(
        tmp_path,
        [("fail", [F1], 0.5), ("pass", [F1], 1.0)],
    )
    assert _count_lines(logs_dir / "generate.log") == 2
    assert field(result, "stop_reason") == "passed"