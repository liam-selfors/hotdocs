# hotdocs-criterion: sha256:fcaafdb68dc5f2cefa1e4ba3e37cd520434fc3c8725081e809d2829abf98d013
import json
from pathlib import Path

import generation_loop


F1 = "run(a) is documented, but gen/widget/widget.py defines run(a, b)"
F2 = "run(a) is documented, but gen/widget/widget.py defines run(a, c)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMMON_HEAD = (
    "import json\n"
    "\n"
    "def _log(log_path, name, detail=None):\n"
    "    with open(log_path, 'a', encoding='utf-8') as fh:\n"
    "        fh.write(json.dumps({'call': name, 'detail': detail}) + '\\n')\n"
    "\n"
    "def _count(log_path, name):\n"
    "    try:\n"
    "        with open(log_path, 'r', encoding='utf-8') as fh:\n"
    "            lines = [l for l in fh.read().splitlines() if l.strip()]\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "    return sum(1 for l in lines if json.loads(l)['call'] == name)\n"
    "\n"
)


def _write(path, source):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def make_repo(root, overall_seq, findings_seq, score_seq):
    root.mkdir(parents=True, exist_ok=True)
    log = root / "calls.log"
    log_repr = repr(str(log))

    generator_src = (
        COMMON_HEAD
        + "LOG = " + log_repr + "\n"
        + "\n"
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        + "    _log(LOG, 'generate', retry_feedback)\n"
        + "    return {\n"
        + "        'component_id': 'comp-widget',\n"
        + "        'spec_bundle_hash': 'sha256:abc',\n"
        + "        'model': model,\n"
        + "        'prompt_version': 'v12',\n"
        + "        'cache_hit': False,\n"
        + "        'files': {'widget.py': 'X = 1'},\n"
        + "        'model_call_error': None,\n"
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
        + "    _log(LOG, 'commit_cache')\n"
        + "    return None\n"
    )
    _write(root / "gen" / "generator" / "generator.py", generator_src)

    surface_src = (
        COMMON_HEAD
        + "LOG = " + log_repr + "\n"
        + "GATE_VERSION = 'surface-checker@1.2.0'\n"
        + "\n"
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        + "    _log(LOG, 'check_surface', component_id)\n"
        + "    return {'ok': True, 'findings': []}\n"
    )
    _write(root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verifier_src = (
        COMMON_HEAD
        + "LOG = " + log_repr + "\n"
        + "OVERALL = " + repr(list(overall_seq)) + "\n"
        + "FINDINGS = " + repr([list(f) for f in findings_seq]) + "\n"
        + "SCORES = " + repr(list(score_seq)) + "\n"
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "\n"
        + "def _pick(seq, n):\n"
        + "    return seq[n] if n < len(seq) else seq[-1]\n"
        + "\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    n = _count(LOG, 'verify')\n"
        + "    _log(LOG, 'verify', component_id)\n"
        + "    score = _pick(SCORES, n)\n"
        + "    killed = int(round(score * 10))\n"
        + "    return {\n"
        + "        'component_id': component_id,\n"
        + "        'criteria': [{'id': 'AC-W-1', 'covers': 'R-W-1', 'kind': 'generated-test', 'result': 'pass'}],\n"
        + "        'requirement_results': {'R-W-1': 'pass'},\n"
        + "        'interface_drift': True,\n"
        + "        'interface_drift_findings': list(_pick(FINDINGS, n)),\n"
        + "        'mutation_score': score,\n"
        + "        'mutation_error': None,\n"
        + "        'mutation_threshold': 0.8,\n"
        + "        'mutation_mutants': 10,\n"
        + "        'mutation_killed': killed,\n"
        + "        'mutation_survivors': ['widget.py:1: 1 -> 2'] * (10 - killed),\n"
        + "        'assets': [],\n"
        + "        'drivers': [],\n"
        + "        'overall': _pick(OVERALL, n),\n"
        + "    }\n"
    )
    _write(root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verifier_src)

    test_author_src = (
        COMMON_HEAD
        + "LOG = " + log_repr + "\n"
        + "GATE_VERSION = 'generated_test@3.0.0'\n"
        + "\n"
        + "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        + "    _log(LOG, 'author_test')\n"
        + "    return {\n"
        + "        'component_id': 'comp-widget',\n"
        + "        'criterion_id': 'AC-W-1',\n"
        + "        'model': model,\n"
        + "        'seed': seed,\n"
        + "        'prompt_version': 'v1',\n"
        + "        'cache_hit': False,\n"
        + "        'file': {'path': 'verification/widget/generated-test/test_ac_w_1.py', 'content': ''},\n"
        + "        'model_call_error': None,\n"
        + "        'repair_attempts': 0,\n"
        + "        'probe_findings': [],\n"
        + "    }\n"
    )
    _write(root / "gen" / "test-author" / "test_author.py", test_author_src)

    endpoint_src = (
        COMMON_HEAD
        + "LOG = " + log_repr + "\n"
        + "DEFAULT_TIMEOUT_SECONDS = 600\n"
        + "\n"
        + "def complete(prompt, model, *, backend=None, **params):\n"
        + "    _log(LOG, 'complete')\n"
        + "    return {'text': 'pass', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
    )
    _write(root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    return log


def calls(log, name):
    if not log.exists():
        return 0
    lines = [l for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
    return sum(1 for l in lines if json.loads(l)["call"] == name)


def run(repo_root):
    bundle = {"component_id": "comp-widget"}
    return generation_loop.run_attempts(
        "comp-widget", bundle, repo_root, "m", max_attempts=3
    )


def test_same_drift_twice_stops_as_repeated_failure(tmp_path):
    repo_root = tmp_path / "repo"
    log = make_repo(repo_root, ["fail"], [[F1]], [1.0])
    result = run(repo_root)
    assert calls(log, "generate") == 2
    assert field(result, "stop_reason") == "repeated_failure"


def test_differing_drift_runs_to_max_attempts(tmp_path):
    repo_root = tmp_path / "repo"
    log = make_repo(repo_root, ["fail"], [[F1], [F2], [F1]], [1.0])
    result = run(repo_root)
    assert calls(log, "generate") == 3
    assert field(result, "stop_reason") == "max_attempts"


def test_low_score_with_drift_does_not_stop_as_mutation(tmp_path):
    repo_root = tmp_path / "repo"
    log = make_repo(repo_root, ["fail", "pass"], [[F1]], [0.5])
    result = run(repo_root)
    assert calls(log, "generate") == 2
    assert field(result, "stop_reason") == "passed"