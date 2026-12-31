# hotdocs-criterion: sha256:0d7823ea84ceaf248e98e6ce5973ab044a03345cb2929c2a23766952083d452c
import json
from pathlib import Path

import generation_loop


F1 = "run(a) is documented, but gen/widget/widget.py defines run(a, b)"
F2 = "run(a) is documented, but gen/widget/widget.py defines run(a, c)"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _report(overall, drift, findings, criteria):
    return {
        "component_id": "comp-widget",
        "criteria": criteria,
        "requirement_results": {},
        "interface_drift": drift,
        "interface_drift_findings": findings,
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": overall,
    }


def _failed(cid, covers):
    return {
        "id": cid,
        "covers": covers,
        "kind": "generated-test",
        "result": "fail",
        "failure_detail": None,
        "failure_origin": "implementation",
    }


def _passed(cid, covers):
    return {"id": cid, "covers": covers, "kind": "generated-test", "result": "pass"}


def _plant(repo_root, log_dir, reports):
    repo_root = Path(repo_root)
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    gen_log = log_dir / "generate.log"
    verify_log = log_dir / "verify.log"
    other_log = log_dir / "other.log"

    base_gen = {
        "component_id": "comp-widget",
        "spec_bundle_hash": "sha256:h",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"widget.py": "X = 1"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }

    gen_src = (
        "import copy\n"
        "import json\n"
        "LOG = " + repr(str(gen_log)) + "\n"
        "OTHER = " + repr(str(other_log)) + "\n"
        "BASE = " + repr(base_gen) + "\n"
        "def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(retry_feedback) + '\\n')\n"
        "    r = copy.deepcopy(BASE)\n"
        "    try:\n"
        "        r['component_id'] = bundle.get('component_id', 'comp-widget')\n"
        "    except Exception:\n"
        "        pass\n"
        "    r['model'] = model\n"
        "    r['retry_feedback'] = list(retry_feedback) if retry_feedback is not None else None\n"
        "    return r\n"
        "def commit_cache(result, repo_root=None):\n"
        "    with open(OTHER, 'a', encoding='utf-8') as f:\n"
        "        f.write('commit_cache\\n')\n"
        "    return None\n"
    )
    _write(repo_root / "gen" / "generator" / "generator.py", gen_src)

    agentic_src = (
        "import copy\n"
        "import json\n"
        "LOG = " + repr(str(gen_log)) + "\n"
        "BASE = " + repr(base_gen) + "\n"
        "def generate_agentic(bundle, model, retry_feedback=None, *, repo_root=None,\n"
        "                     allow_unisolated_exec=False, max_turns=40, max_tool_calls=120,\n"
        "                     wall_seconds=1800.0, claude_command='claude'):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(retry_feedback) + '\\n')\n"
        "    r = copy.deepcopy(BASE)\n"
        "    r['mode'] = 'agentic'\n"
        "    r['retry_feedback'] = list(retry_feedback) if retry_feedback is not None else None\n"
        "    return r\n"
    )
    _write(repo_root / "gen" / "agentic-generator" / "agentic_generator.py", agentic_src)

    surface_src = (
        "OTHER = " + repr(str(other_log)) + "\n"
        "def check_surface(component_id, repo_root, code_dir=None):\n"
        "    with open(OTHER, 'a', encoding='utf-8') as f:\n"
        "        f.write('check_surface\\n')\n"
        "    return {'ok': True, 'findings': []}\n"
    )
    _write(repo_root / "gen" / "surface-checker" / "surface_checker.py", surface_src)

    verify_src = (
        "import copy\n"
        "import os\n"
        "LOG = " + repr(str(verify_log)) + "\n"
        "REPORTS = " + repr(reports) + "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    n = 0\n"
        "    if os.path.exists(LOG):\n"
        "        with open(LOG, encoding='utf-8') as f:\n"
        "            n = len([l for l in f.read().splitlines() if l.strip()])\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write('verify\\n')\n"
        "    r = copy.deepcopy(REPORTS[min(n, len(REPORTS) - 1)])\n"
        "    r['component_id'] = component_id\n"
        "    return r\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", verify_src)

    author_src = (
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    return {'model_call_error': None, 'file': None}\n"
    )
    _write(repo_root / "gen" / "test-author" / "test_author.py", author_src)

    endpoint_src = (
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    return {'text': 'pass', 'model': 'm', 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)

    vision_src = (
        "def complete_with_images(prompt, images, model, *, repo_root=None,\n"
        "                         claude_command='claude', backend=None):\n"
        "    return {'text': 'pass', 'model': model, 'backend': 'injected', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-vision" / "llm_vision.py", vision_src)

    return gen_log


def _received(gen_log):
    lines = [l for l in Path(gen_log).read_text(encoding="utf-8").splitlines() if l.strip()]
    return [json.loads(l) for l in lines]


def test_feedback_carries_ids_and_drift_lines(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    reports = [
        _report("fail", True, [F1], [_failed("AC-W-1", "R-W-1")]),
        _report("fail", True, [F2], [_passed("AC-W-1", "R-W-1")]),
        _report("pass", False, [], []),
    ]
    gen_log = _plant(repo_root, tmp_path / "logs", reports)

    result = generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
        retry_feedback=["R-W-9"],
    )

    expected = [
        ["R-W-9"],
        ["R-W-1", "R-W-9", "interface drift: " + F1],
        ["R-W-1", "R-W-9", "interface drift: " + F2],
    ]
    received = _received(gen_log)
    assert received == expected

    attempts = list(field(result, "attempts"))
    assert len(attempts) == 3
    for attempt, got in zip(attempts, received):
        assert list(field(attempt, "retry_feedback")) == got

    assert [list(field(a, "failed_requirements")) for a in attempts] == [["R-W-1"], [], []]
    assert field(result, "passed") is True


def test_first_attempt_without_feedback_then_drift_lines_only(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    reports = [
        _report("fail", True, [F1, F2], []),
        _report("pass", False, [], []),
    ]
    gen_log = _plant(repo_root, tmp_path / "logs", reports)

    generation_loop.run_attempts(
        "comp-widget", {"component_id": "comp-widget"}, repo_root, "m",
    )

    assert _received(gen_log) == [
        None,
        ["interface drift: " + F1, "interface drift: " + F2],
    ]