# hotdocs-criterion: sha256:c507cd6accbe046a0c4523edbbaf7f4839e48a455801408b84d49d2e99428fb7
import json
from pathlib import Path

import pytest

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------------------
# Stand-in shapes (specs/architecture/stand-in-shapes.md)
# ---------------------------------------------------------------------------


def _V(**over):
    v = {
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }
    v.update(over)
    return v


def _L():
    return {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _S():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _gen(**over):
    g = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:h",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {"foo.py": "x = 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    g.update(over)
    return g


def _attempt(outcome, **over):
    a = {
        "number": 1,
        "outcome": outcome,
        "retry_feedback": [],
        "error_category": None,
        "surface_ok": True,
        "overall": "pass",
        "failed_requirements": [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }
    a.update(over)
    return a


def _loop(**over):
    r = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [_attempt("passed")],
        "generation_result": _gen(),
        "verification_report": _V(),
        "surface_report": {"ok": True, "findings": []},
    }
    r.update(over)
    return r


def _failed_loop(attempt, **over):
    r = _loop(passed=False, stop_reason="max_attempts", attempts=[attempt])
    r.update(over)
    return r


def _verification_failed_loop(report):
    return _failed_loop(
        _attempt(
            "verification_failed",
            overall="fail",
            failed_requirements=["R-FOO-001"],
        ),
        verification_report=report,
    )


# ---------------------------------------------------------------------------
# Building the fake repository
# ---------------------------------------------------------------------------


def _header(log):
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log)) + "\n"
        "\n"
        "\n"
        "def _log(fn, data):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'fn': fn, 'data': data}, default=repr) + '\\n')\n"
        "\n"
        "\n"
    )


def _write(root, slug, source):
    d = root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (slug.replace("-", "_") + ".py")).write_text(source, encoding="utf-8")


def _build(tmp_path, loop):
    root = tmp_path / "repo"
    log = tmp_path / "calls.log"
    comp = root / "specs" / "components" / "foo"
    comp.mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n",
        encoding="utf-8",
    )
    h = _header(log)

    miss = {
        "hit": False,
        "reason": "no manifest",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }
    _write(
        root,
        "provenance-checker",
        h
        + "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', {'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', {'component_id': component_id})\n"
        "    return _Key()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', {'component_id': component_id})\n"
        "    return " + repr(miss) + "\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', {'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "            'written_at': None}\n",
    )

    bundle = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:h",
        "spec": "spec",
        "interface": "interface",
        "constraints": "",
        "dependency_interfaces": {},
        "dependency_context": {},
        "dependency_usage": {},
        "vars": {},
        "glossary": "",
        "hint_code": None,
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "indirect_code": {},
        "testing_hash": "sha256:e",
    }
    _write(
        root,
        "spec-bundle-assembler",
        h
        + "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', {'component_id': component_id, 'mode': mode})\n"
        "    return " + repr(bundle) + "\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', {'component_id': component_id})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log('criterion_headers', {'component_id': component_id})\n"
        "    return {}\n",
    )

    _write(
        root,
        "generation-loop",
        h
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "\n"
        "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', {'component_id': component_id, 'model': model, 'seed': seed,\n"
        "                          'retry_feedback': retry_feedback, 'mode': mode,\n"
        "                          'max_attempts': max_attempts})\n"
        "    return " + repr(loop) + "\n"
        "\n"
        "\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures', {'model': model, 'seed': seed})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n",
    )

    _write(
        root,
        "provenance-tracker",
        h
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', {'component_id': component_id})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n",
    )

    _write(
        root,
        "verifier-orchestrator",
        h
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    _log('verify', {'component_id': component_id, 'mutate': mutate})\n"
        "    return " + repr(_V()) + "\n",
    )

    _write(
        root,
        "license-scanner",
        h
        + "def scan(component_id, repo_root):\n"
        "    _log('license_scan', {'component_id': component_id})\n"
        "    return " + repr(_L()) + "\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('license_gate_version', {})\n"
        "    return 'ls@1'\n",
    )

    _write(
        root,
        "secret-scanner",
        h
        + "def scan(repo_root):\n"
        "    _log('secret_scan', {})\n"
        "    return " + repr(_S()) + "\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('secret_gate_version', {})\n"
        "    return 'ss@1'\n",
    )

    _write(
        root,
        "provenance-writer",
        h
        + "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', {'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', {'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "\n"
        "def code_files(component_id, repo_root):\n"
        "    _log('code_files', {'component_id': component_id})\n"
        "    return {}\n",
    )

    _write(
        root,
        "spec-reviewer",
        h
        + "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', {'component_id': component_id})\n"
        "    return []\n",
    )

    return root, log


def _calls(log):
    if not log.exists():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _run_text(tmp_path, capsys, loop):
    root, log = _build(tmp_path, loop)
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(root)]
    )
    out, _err = capsys.readouterr()
    return rc, out


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_json_passed_with_equals_flags(tmp_path, capsys):
    root, log = _build(tmp_path, _loop())
    rc = component_gate_runner.main(
        [
            "generate",
            "comp-foo",
            "--model=m",
            "--seed=2",
            "--retry-feedback=R-FOO-001,R-FOO-002",
            "--repo-root=" + str(root),
            "--format=json",
        ]
    )
    out, _err = capsys.readouterr()
    assert rc == 0
    doc = json.loads(out)
    assert field(doc, "blocked") is False
    runs = [c for c in _calls(log) if c["fn"] == "run_attempts"]
    assert len(runs) == 1
    data = runs[0]["data"]
    assert data["model"] == "m"
    assert data["seed"] == 2
    assert data["retry_feedback"] == ["R-FOO-001", "R-FOO-002"]


def test_text_passed_with_space_separated_flags(tmp_path, capsys):
    root, log = _build(tmp_path, _loop())
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model", "m", "--repo-root", str(root), "--format", "text"]
    )
    out, _err = capsys.readouterr()
    assert rc == 0
    assert "comp-foo" in out
    assert "passed" in out
    assert "attempt 1: passed" in out


def test_model_call_error_text(tmp_path, capsys):
    loop = _failed_loop(
        _attempt(
            "generation_failed",
            error_category="empty_response",
            surface_ok=None,
            overall=None,
        ),
        generation_result=_gen(
            files={},
            model_call_error={"category": "empty_response", "message": "no files"},
        ),
        verification_report=None,
        surface_report=None,
    )
    rc, out = _run_text(tmp_path, capsys, loop)
    assert rc == 1
    assert "model_call_error: empty_response: no files" in out


def test_surface_failed_text(tmp_path, capsys):
    loop = _failed_loop(
        _attempt("surface_failed", surface_ok=False, overall=None),
        generation_result=_gen(files={"static/a.js": "let a = 1;\n"}),
        verification_report=None,
        surface_report={
            "ok": False,
            "findings": [{"kind": "import_error", "message": "static/a.js: no interface file"}],
        },
    )
    rc, out = _run_text(tmp_path, capsys, loop)
    assert rc == 1
    assert "surface_check_failed" in out
    assert "surface: static/a.js: no interface file" in out


def test_test_authoring_failed_text(tmp_path, capsys):
    report = _V(
        overall="fail",
        criteria=[
            {
                "id": "AC-FOO-001",
                "covers": "R-FOO-001",
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {
                    "message": "test authoring failed: network: dropped",
                    "expected": None,
                    "actual": None,
                },
                "failure_origin": "test",
            }
        ],
        requirement_results={"R-FOO-001": "fail"},
    )
    rc, out = _run_text(tmp_path, capsys, _verification_failed_loop(report))
    assert rc == 1
    assert "test_authoring_failed" in out
    assert "AC-FOO-001: test authoring failed: network: dropped" in out


def test_json_converts_set_actual_sorted(tmp_path, capsys):
    report = _V(
        overall="fail",
        criteria=[
            {
                "id": "AC-FOO-001",
                "covers": "R-FOO-001",
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {
                    "message": "sets differ",
                    "expected": ["a"],
                    "actual": {"b", "a"},
                },
                "failure_origin": "implementation",
            }
        ],
        requirement_results={"R-FOO-001": "fail"},
    )
    root, log = _build(tmp_path, _verification_failed_loop(report))
    rc = component_gate_runner.main(
        ["generate", "comp-foo", "--model=m", "--repo-root=" + str(root), "--format=json"]
    )
    out, _err = capsys.readouterr()
    assert rc == 1
    doc = json.loads(out)
    verification = field(doc, "verification")
    criteria = field(verification, "criteria")
    failed = [c for c in criteria if field(c, "result") == "fail"]
    assert len(failed) == 1
    assert field(field(failed[0], "failure_detail"), "actual") == ["a", "b"]


def test_mutation_error_text(tmp_path, capsys):
    report = _V(
        overall="fail",
        mutation_score=None,
        mutation_threshold=None,
        mutation_mutants=None,
        mutation_killed=None,
        mutation_error="mutation baseline failed in the sandbox: pytest exited 1",
    )
    rc, out = _run_text(tmp_path, capsys, _verification_failed_loop(report))
    assert rc == 1
    assert "mutation_error: mutation baseline failed in the sandbox: pytest exited 1" in out


def test_mutation_score_below_threshold_text(tmp_path, capsys):
    report = _V(
        overall="fail",
        criteria=[
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}
        ],
        requirement_results={"R-FOO-001": "pass"},
        mutation_score=0.6052631578947368,
        mutation_killed=23,
        mutation_mutants=38,
        mutation_threshold=0.8,
        mutation_survivors=["foo.py:12: a < b -> a >= b"],
        mutation_error=None,
    )
    rc, out = _run_text(tmp_path, capsys, _verification_failed_loop(report))
    assert rc == 1
    assert "verification_failed" in out
    assert "mutation: 0.605 (23/38) < 0.80" in out
    assert "  survived: foo.py:12: a < b -> a >= b" in out


def test_implementation_failure_text(tmp_path, capsys):
    report = _V(
        overall="fail",
        criteria=[
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "generated-test",
                "result": "fail",
                "failure_detail": {"message": "expected 3, got 4", "expected": 3, "actual": 4},
                "failure_origin": "implementation",
            }
        ],
        requirement_results={"R-FOO-002": "fail"},
    )
    rc, out = _run_text(tmp_path, capsys, _verification_failed_loop(report))
    assert rc == 1
    assert "AC-FOO-002: expected 3, got 4" in out


def test_license_scan_not_evaluated_text(tmp_path, capsys):
    _rc, out = _run_text(tmp_path, capsys, _loop())
    assert "license_scan not evaluated: no-reference-corpus" in out


@pytest.mark.parametrize(
    "case",
    [
        "no_model",
        "unknown_component",
        "bad_seed",
        "bad_format",
        "unknown_argument",
        "wrong_first_word",
        "model_last_no_value",
    ],
)
def test_usage_errors(tmp_path, capsys, case):
    root, log = _build(tmp_path, _loop())
    r = str(root)
    argv = {
        "no_model": ["generate", "comp-foo", "--repo-root=" + r],
        "unknown_component": ["generate", "comp-nope", "--model=m", "--repo-root=" + r],
        "bad_seed": ["generate", "comp-foo", "--model=m", "--seed=x", "--repo-root=" + r],
        "bad_format": ["generate", "comp-foo", "--model=m", "--format=bogus", "--repo-root=" + r],
        "unknown_argument": [
            "generate",
            "comp-foo",
            "--model=m",
            "--hotdocs-smoke-unknown",
            "--repo-root=" + r,
        ],
        "wrong_first_word": ["build", "comp-foo", "--model=m", "--repo-root=" + r],
        "model_last_no_value": ["generate", "comp-foo", "--repo-root=" + r, "--model"],
    }[case]
    rc = component_gate_runner.main(argv)
    _out, err = capsys.readouterr()
    assert rc == 2
    lines = err.splitlines()
    assert lines, "nothing was printed to stderr"
    assert lines[0].startswith("usage error: ")
    assert _calls(log) == []