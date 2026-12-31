# hotdocs-criterion: sha256:7bd650b3f70cba07e17ce040da821b9b13880dd9f9b8bc2f2a317ca44c43f12a
import json
from pathlib import Path

import pytest

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


LOG_HELPER = (
    "import json\n"
    "from pathlib import Path\n"
    "def _log(name, args):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps([name, args]) + '\\n')\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _test_file(repo_root):
    return repo_root / "verification" / "widget" / "generated-test" / "test_ac_w_1.py"


def _build_repo(tmp_path, rewrite):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    header = "LOG = " + repr(str(log)) + "\n" + LOG_HELPER

    generator_src = header + (
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generate', [model, retry_feedback])\n"
        "    cid = bundle.get('component_id', 'comp-widget') if hasattr(bundle, 'get') else 'comp-widget'\n"
        "    return {'component_id': cid, 'spec_bundle_hash': 'sha256:h', 'model': 'm',\n"
        "            'prompt_version': 'v1', 'cache_hit': False, 'files': {'widget.py': 'X = 1'},\n"
        "            'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
        "            'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "            'isolation': None}\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache', [])\n"
        "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", generator_src)

    agentic_src = header + (
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    _log('generate_agentic', [model, retry_feedback])\n"
        "    cid = bundle.get('component_id', 'comp-widget') if hasattr(bundle, 'get') else 'comp-widget'\n"
        "    return {'component_id': cid, 'spec_bundle_hash': 'sha256:h', 'model': 'm',\n"
        "            'prompt_version': 'v1', 'cache_hit': False, 'files': {'widget.py': 'X = 1'},\n"
        "            'model_call_error': None, 'refused': None, 'retry_feedback': None,\n"
        "            'mode': 'single', 'transcript_sha256': None, 'turns': 1, 'tool_calls': 0,\n"
        "            'isolation': None}\n"
    )
    _write(repo_root / "gen" / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = header + (
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface', [component_id])\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verify_src = header + (
        "REWRITE = " + repr(bool(rewrite)) + "\n"
        "CALLS = [0]\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', [component_id])\n"
        "    CALLS[0] += 1\n"
        "    if REWRITE:\n"
        "        p = Path(repo_root) / 'verification' / 'widget' / 'generated-test' / 'test_ac_w_1.py'\n"
        "        p.parent.mkdir(parents=True, exist_ok=True)\n"
        "        p.write_text('y = ' + str(1000 + CALLS[0]), encoding='utf-8')\n"
        "    return {'component_id': component_id,\n"
        "            'criteria': [{'id': 'AC-W-1', 'kind': 'generated-test', 'result': 'fail',\n"
        "                          'failure_origin': 'implementation', 'covers': 'R-W-1',\n"
        "                          'failure_detail': None}],\n"
        "            'requirement_results': {}, 'interface_drift': False,\n"
        "            'interface_drift_findings': [], 'mutation_score': 1.0,\n"
        "            'mutation_error': None, 'mutation_threshold': 0.8,\n"
        "            'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],\n"
        "            'assets': [], 'drivers': [], 'containment': 'contained by the caller',\n"
        "            'overall': 'fail'}\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    author_src = header + (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    _log('author_test', [model, seed])\n"
        "    return {'authored': True}\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = header + (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log('complete', [model])\n"
        "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = header + (
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    _log('complete_with_images', [model])\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)

    _write(_test_file(repo_root), "x = 1")
    return repo_root, log


def _run(repo_root, max_attempts):
    return generation_loop.run_attempts(
        "comp-widget",
        {"component_id": "comp-widget"},
        repo_root,
        "m",
        max_attempts=max_attempts,
    )


def _reauthored(result):
    return [field(a, "reauthored_tests") for a in field(result, "attempts")]


def _verify_calls(log):
    if not log.exists():
        return 0
    count = 0
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip() and json.loads(line)[0] == "verify":
            count += 1
    return count


def test_unchanged_failing_test_is_deleted_once_before_a_later_attempt(tmp_path):
    repo_root, log = _build_repo(tmp_path, rewrite=False)
    result = _run(repo_root, 3)
    assert _verify_calls(log) == 3
    assert _reauthored(result) == [[], ["AC-W-1"], []]
    assert not _test_file(repo_root).exists()


def test_test_rewritten_every_attempt_is_never_deleted(tmp_path):
    repo_root, log = _build_repo(tmp_path, rewrite=True)
    result = _run(repo_root, 3)
    assert _verify_calls(log) == 3
    reauthored = _reauthored(result)
    assert len(reauthored) == 3
    for entry in reauthored:
        assert entry == []
    assert _test_file(repo_root).exists()


def test_no_deletion_after_the_last_attempt(tmp_path):
    repo_root, log = _build_repo(tmp_path, rewrite=False)
    result = _run(repo_root, 2)
    assert _verify_calls(log) == 2
    assert _reauthored(result) == [[], []]
    assert _test_file(repo_root).exists()
    assert _test_file(repo_root).read_text(encoding="utf-8") == "x = 1"