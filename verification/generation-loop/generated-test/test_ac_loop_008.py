# hotdocs-criterion: sha256:968f597ea5da007870dbb964aac53cab77fd1b0ad09b506b767807a2d7468563
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _gen_result(files, error_category):
    return {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:h",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": files,
        "model_call_error": (
            None if error_category is None
            else {"category": error_category, "message": "m"}
        ),
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_stand_ins(repo_root, log_dir):
    results = [
        _gen_result({}, "missing_asset"),
        _gen_result({}, "malformed_layout"),
        _gen_result({"widget.py": "X = 1"}, None),
    ]
    gen_log = str(log_dir / "generate.log")
    commit_log = str(log_dir / "commit_cache.log")
    surface_log = str(log_dir / "check_surface.log")
    verify_log = str(log_dir / "verify.log")
    agentic_log = str(log_dir / "generate_agentic.log")
    author_log = str(log_dir / "author_test.log")
    complete_log = str(log_dir / "complete.log")
    vision_log = str(log_dir / "complete_with_images.log")

    generator_src = (
        "import copy\n"
        "import json\n"
        "LOG = " + repr(gen_log) + "\n"
        "COMMIT_LOG = " + repr(commit_log) + "\n"
        "RESULTS = " + repr(results) + "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'model': model, 'feedback': retry_feedback}) + '\\n')\n"
        "    with open(LOG, encoding='utf-8') as f:\n"
        "        n = sum(1 for line in f if line.strip())\n"
        "    return copy.deepcopy(RESULTS[min(n, len(RESULTS)) - 1])\n"
        "def commit_cache(result, repo_root=None):\n"
        "    with open(COMMIT_LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('commit_cache\\n')\n"
        "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    agentic_src = (
        "LOG = " + repr(agentic_log) + "\n"
        "RESULT = " + repr(results[2]) + "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('generate_agentic\\n')\n"
        "    return dict(RESULT)\n"
    )
    _write(repo_root / "gen" / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        "LOG = " + repr(surface_log) + "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(repr(component_id) + '\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verify_src = (
        "LOG = " + repr(verify_log) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(repr(component_id) + '\\n')\n"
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
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    author_src = (
        "LOG = " + repr(author_log) + "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('author_test\\n')\n"
        "    return {'authored': True}\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    complete_src = (
        "LOG = " + repr(complete_log) + "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('complete\\n')\n"
        "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", complete_src)

    vision_src = (
        "LOG = " + repr(vision_log) + "\n"
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('complete_with_images\\n')\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)

    return Path(gen_log)


def test_ac_loop_008(tmp_path):
    repo_root = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    repo_root.mkdir()
    log_dir.mkdir()
    gen_log = _plant_stand_ins(repo_root, log_dir)

    bundle = {"component_id": "comp-widget"}
    result = generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )

    assert gen_log.is_file()
    gen_calls = [line for line in gen_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(gen_calls) == 3

    attempts = field(result, "attempts")
    assert len(attempts) == 3
    assert [field(a, "outcome") for a in attempts] == [
        "generation_failed", "generation_failed", "passed",
    ]
    assert [field(a, "error_category") for a in attempts] == [
        "missing_asset", "malformed_layout", None,
    ]
    assert field(result, "passed") is True
    assert field(result, "stop_reason") == "passed"