# hotdocs-criterion: sha256:96b81445ae42c16033c5a4f2dbeb14520f0851d87ae51b8dc71726ce1c0373f0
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


LOG_HELPERS = (
    "import json\n"
    "import types\n"
    "\n"
    "def _log(name, data):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps([name, data], default=str) + '\\n')\n"
    "\n"
    "def _count(name):\n"
    "    try:\n"
    "        with open(LOG, encoding='utf-8') as f:\n"
    "            lines = [l for l in f.read().splitlines() if l.strip()]\n"
    "    except FileNotFoundError:\n"
    "        return 0\n"
    "    return sum(1 for l in lines if json.loads(l)[0] == name)\n"
    "\n"
)


def _generator_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPERS
        + "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    _log('generate', {'model': model, 'feedback': retry_feedback})\n"
        "    return types.SimpleNamespace(\n"
        "        component_id='comp-widget',\n"
        "        spec_bundle_hash='sha256:h',\n"
        "        model='m',\n"
        "        prompt_version='v1',\n"
        "        cache_hit=False,\n"
        "        files={'widget.py': 'X = 1'},\n"
        "        model_call_error=None,\n"
        "        refused=None,\n"
        "        retry_feedback=retry_feedback,\n"
        "        mode='single',\n"
        "        transcript_sha256=None,\n"
        "        turns=1,\n"
        "        tool_calls=0,\n"
        "        isolation=None,\n"
        "    )\n"
        "\n"
        "def commit_cache(result, repo_root=None):\n"
        "    _log('commit_cache', {})\n"
        "    return None\n"
    )


def _surface_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + LOG_HELPERS
        + "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    _log('check_surface', {'component_id': component_id})\n"
        "    return {'ok': True, 'findings': []}\n"
        "\n"
        "GATE_VERSION = 'surface-checker@1.2.0'\n"
    )


def _verifier_source(log_path, plans):
    # plans: list of (overall, findings, mutation_score); the last repeats.
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + "PLANS = " + repr(plans) + "\n"
        + LOG_HELPERS
        + "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    n = _count('verify')\n"
        "    _log('verify', {'component_id': component_id})\n"
        "    overall, findings, score = PLANS[min(n, len(PLANS) - 1)]\n"
        "    killed = int(round(score * 10))\n"
        "    return types.SimpleNamespace(\n"
        "        component_id=component_id,\n"
        "        criteria=[{'id': 'AC-W-1', 'covers': 'R-W-1', 'kind': 'generated-test', 'result': 'pass'}],\n"
        "        requirement_results={},\n"
        "        interface_drift=(overall == 'fail'),\n"
        "        interface_drift_findings=list(findings),\n"
        "        mutation_score=score,\n"
        "        mutation_error=None,\n"
        "        mutation_threshold=0.8,\n"
        "        mutation_mutants=10,\n"
        "        mutation_killed=killed,\n"
        "        mutation_survivors=[],\n"
        "        assets=[],\n"
        "        drivers=[],\n"
        "        containment='contained by the caller',\n"
        "        overall=overall,\n"
        "    )\n"
        "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
    )


def _setup(tmp_path, plans):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write(repo_root / "gen" / "generator" / "generator.py", _generator_source(log_path))
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", _surface_source(log_path))
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        _verifier_source(log_path, plans),
    )
    return repo_root, log_path


def _calls(log_path, name):
    if not log_path.exists():
        return []
    out = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry[0] == name:
                out.append(entry[1])
    return out


def _run(repo_root):
    return generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m", max_attempts=3
    )


def test_same_drift_twice_is_a_repeat(tmp_path):
    repo_root, log_path = _setup(tmp_path, [("fail", [F1], 1.0)])
    result = _run(repo_root)
    assert len(_calls(log_path, "generate")) == 2
    assert field(result, "stop_reason") == "repeated_failure"
    assert field(result, "passed") is False


def test_different_drift_is_not_a_repeat(tmp_path):
    repo_root, log_path = _setup(
        tmp_path,
        [("fail", [F1], 1.0), ("fail", [F2], 1.0), ("fail", [F1], 1.0)],
    )
    result = _run(repo_root)
    assert len(_calls(log_path, "generate")) == 3
    assert field(result, "stop_reason") == "max_attempts"
    assert field(result, "passed") is False


def test_low_score_with_drift_does_not_stop_on_mutation(tmp_path):
    repo_root, log_path = _setup(
        tmp_path,
        [("fail", [F1], 0.5), ("pass", [], 1.0)],
    )
    result = _run(repo_root)
    assert len(_calls(log_path, "generate")) == 2
    assert field(result, "stop_reason") == "passed"
    assert field(result, "passed") is True