# hotdocs-criterion: sha256:cbcb21430b1add04e47a463376401e6dae9bce87d179824c3034208bd87b94f9
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _test_file(repo_root):
    return repo_root / "verification" / "widget" / "generated-test" / "test_ac_w_1.py"


def _build_fixture(repo_root, log, rewrite):
    _write(_test_file(repo_root), "x = 1")

    gen_src = (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'call': 'generate', 'feedback': retry_feedback}) + '\\n')\n"
        "    return {\n"
        "        'component_id': 'comp-widget',\n"
        "        'spec_bundle_hash': 'sha256:' + '0' * 64,\n"
        "        'model': model,\n"
        "        'prompt_version': 'v12',\n"
        "        'cache_hit': False,\n"
        "        'files': {'widget.py': 'def f():\\n    return 1\\n'},\n"
        "        'model_call_error': None,\n"
        "        'refused': None,\n"
        "        'retry_feedback': retry_feedback,\n"
        "        'mode': 'single',\n"
        "        'transcript_sha256': None,\n"
        "        'turns': 1,\n"
        "        'tool_calls': 0,\n"
        "        'isolation': None,\n"
        "    }\n"
        "def commit_cache(result, repo_root=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'call': 'commit_cache'}) + '\\n')\n"
        "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", gen_src)

    surf_src = (
        "import json\n"
        "LOG = " + repr(str(log)) + "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'call': 'check_surface', 'component_id': component_id}) + '\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surf_src)

    verify_src = (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log)) + "\n"
        "REWRITE = " + repr(bool(rewrite)) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'call': 'verify', 'component_id': component_id}) + '\\n')\n"
        "    if REWRITE:\n"
        "        with open(LOG, 'r', encoding='utf-8') as f:\n"
        "            n = sum(1 for line in f if '\"verify\"' in line)\n"
        "        p = Path(repo_root) / 'verification' / 'widget' / 'generated-test' / 'test_ac_w_1.py'\n"
        "        p.parent.mkdir(parents=True, exist_ok=True)\n"
        "        p.write_text('x = ' + str(100 + n), encoding='utf-8')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [{\n"
        "            'id': 'AC-W-1', 'kind': 'generated-test', 'result': 'fail',\n"
        "            'failure_origin': 'implementation', 'covers': 'R-W-1',\n"
        "            'failure_detail': None,\n"
        "        }],\n"
        "        'requirement_results': {'R-W-1': 'fail'},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': None,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': None,\n"
        "        'mutation_mutants': None,\n"
        "        'mutation_killed': None,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'fail',\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)


def _calls(log, name):
    if not log.exists():
        return []
    out = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            if rec.get("call") == name:
                out.append(rec)
    return out


def _run(repo_root, max_attempts):
    return generation_loop.run_attempts(
        "comp-widget",
        {"component_id": "comp-widget"},
        repo_root,
        "mock-model",
        max_attempts=max_attempts,
    )


def _reauthored(result):
    attempts = field(result, "attempts")
    return [field(a, "reauthored_tests") for a in attempts]


def test_unchanged_failing_test_is_deleted_once_before_next_attempt(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build_fixture(repo_root, log, rewrite=False)

    result = _run(repo_root, 3)

    assert len(_calls(log, "verify")) == 3
    assert _reauthored(result) == [[], ["AC-W-1"], []]
    assert not _test_file(repo_root).exists()


def test_changed_test_file_is_never_reauthored(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build_fixture(repo_root, log, rewrite=True)

    result = _run(repo_root, 3)

    assert len(_calls(log, "verify")) == 3
    reauthored = _reauthored(result)
    assert len(reauthored) == 3
    assert all(r == [] for r in reauthored)
    assert _test_file(repo_root).exists()


def test_no_deletion_when_no_attempt_follows(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    _build_fixture(repo_root, log, rewrite=False)

    result = _run(repo_root, 2)

    assert len(_calls(log, "verify")) == 2
    assert _reauthored(result) == [[], []]
    assert _test_file(repo_root).exists()
    assert _test_file(repo_root).read_text(encoding="utf-8") == "x = 1"