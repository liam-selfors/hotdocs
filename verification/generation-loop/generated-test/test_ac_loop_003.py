# hotdocs-criterion: sha256:4d6514e7c695836ddf2ba25d47a4134fe6e32458b4cb4cfb4748606f566f18d0
import json
from pathlib import Path

import generation_loop


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GENERATOR_BODY = '''
def _log(entry):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\\n")


def generate(bundle, model, retry_feedback=None, *, repo_root=None, llm_backend=None):
    _log({
        "call": "generate",
        "feedback": None if retry_feedback is None else list(retry_feedback),
        "args": repr((bundle, model, retry_feedback, repo_root, llm_backend)),
    })
    return {
        "component_id": "comp-w",
        "spec_bundle_hash": "sha256:abc",
        "model": model,
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"w.py": "x = 1\\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None if retry_feedback is None else list(retry_feedback),
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def commit_cache(result, repo_root=None):
    _log({"call": "commit_cache"})
'''

SURFACE_BODY = '''
def check_surface(component_id, repo_root, code_dir=None):
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"call": "check_surface", "component_id": component_id}) + "\\n")
    return {"ok": True, "findings": []}
'''

VERIFY_BODY = '''
def verify(component_id, repo_root, judge=None, test_author=None):
    with open(COUNTER, "a", encoding="utf-8") as fh:
        fh.write("x\\n")
    with open(COUNTER, "r", encoding="utf-8") as fh:
        n = len(fh.read().splitlines())
    idx = min(n - 1, len(REPORTS) - 1)
    overall, criteria = REPORTS[idx]
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"call": "verify", "index": idx}) + "\\n")
    return {
        "component_id": component_id,
        "criteria": copy.deepcopy(criteria),
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }
'''


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_ac_loop_003(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    counter = tmp_path / "verify_count.txt"

    reports = [
        ("fail", [
            {"id": "AC-W-3", "covers": "R-W-3", "kind": "generated-test",
             "result": "fail", "failure_origin": "implementation"},
            {"id": "AC-W-1", "covers": "R-W-1", "kind": "generated-test",
             "result": "fail", "failure_origin": "test"},
            {"id": "AC-W-2", "covers": "R-W-2", "kind": "generated-test",
             "result": "pass"},
        ]),
        ("fail", [
            {"id": "AC-W-2", "covers": "R-W-2", "kind": "generated-test",
             "result": "fail", "failure_origin": "implementation",
             "failure_detail": {"message": "secret detail"}},
        ]),
        ("pass", [
            {"id": "AC-W-2", "covers": "R-W-2", "kind": "generated-test",
             "result": "pass"},
        ]),
    ]

    _write(
        repo_root / "gen" / "generator" / "generator.py",
        "import json\n" + "LOG = " + repr(str(log)) + "\n" + GENERATOR_BODY,
    )
    _write(
        repo_root / "gen" / "surface-checker" / "surface_checker.py",
        "import json\n" + "LOG = " + repr(str(log)) + "\n" + SURFACE_BODY,
    )
    _write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "import copy\nimport json\n"
        + "LOG = " + repr(str(log)) + "\n"
        + "COUNTER = " + repr(str(counter)) + "\n"
        + "REPORTS = " + repr(reports) + "\n"
        + VERIFY_BODY,
    )

    bundle = {"component_id": "comp-w", "spec_bundle_hash": "sha256:abc"}

    result = generation_loop.run_attempts(
        "comp-w", bundle, repo_root, "claude-sonnet-5",
        max_attempts=3, retry_feedback=["R-W-9", "R-W-9"],
    )

    entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]
    gen_calls = [e for e in entries if e["call"] == "generate"]

    assert [e["feedback"] for e in gen_calls] == [
        ["R-W-9"],
        ["R-W-3", "R-W-9"],
        ["R-W-2", "R-W-3", "R-W-9"],
    ]

    attempts = field(result, "attempts")
    assert [field(a, "failed_requirements") for a in attempts] == [
        ["R-W-3"],
        ["R-W-2"],
        [],
    ]

    for e in gen_calls:
        assert "secret detail" not in e["args"]
        assert "secret detail" not in json.dumps(e["feedback"])