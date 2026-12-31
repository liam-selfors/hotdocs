# hotdocs-criterion: sha256:f37eb6adda5ca698caef15556d2f9864968964dd5241e173fd78283add67d6ca
import io
import json
import sys
from pathlib import Path

import component_gate_runner


H0 = "# hotdocs-criterion: sha256:" + "0" * 64
H1 = "# hotdocs-criterion: sha256:" + "1" * 64
H2 = "# hotdocs-criterion: sha256:" + "2" * 64

STALE_LINE = (
    "comp-foo: tests stale (AC-FOO-002): testing.md or a file on its Uses: "
    "line changed since the record; authoring them again"
)
FRESH_FAIL_LINE = (
    "comp-foo: freshly authored tests fail against the committed code: "
    "AC-FOO-002; regenerating"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PRELUDE = (
    "import json\n"
    "import sys\n"
    "import os\n"
    "from pathlib import Path\n"
    "\n"
    "class Obj(dict):\n"
    "    def __getattr__(self, name):\n"
    "        try:\n"
    "            return self[name]\n"
    "        except KeyError:\n"
    "            raise AttributeError(name)\n"
    "    def to_dict(self):\n"
    "        return dict(self)\n"
    "\n"
    "def _log(entry):\n"
    "    with open(LOG, 'a', encoding='utf-8') as f:\n"
    "        f.write(json.dumps(entry, default=repr) + '\\n')\n"
    "\n"
    "def _V(cid, overall='pass', criteria=None):\n"
    "    return Obj(component_id=cid, criteria=list(criteria or []),\n"
    "               requirement_results={}, interface_drift=False,\n"
    "               interface_drift_findings=[], mutation_score=1.0,\n"
    "               mutation_error=None, mutation_threshold=0.8,\n"
    "               mutation_mutants=10, mutation_killed=10,\n"
    "               mutation_survivors=[], assets=[], drivers=[],\n"
    "               containment='contained by the caller', overall=overall)\n"
    "\n"
    "def _L(cid):\n"
    "    return Obj(component_id=cid, gate_version='ls@1', evaluated=False,\n"
    "               reason='no-reference-corpus', similarity_score=None,\n"
    "               block_threshold=None, blocked=False, matches=[],\n"
    "               notified=False, notification_delivery_error=None,\n"
    "               cache_hit=False)\n"
    "\n"
    "def _S():\n"
    "    return Obj(scope='full', gate_version='ss@1', flagged=False,\n"
    "               matches=[], allowed=[], digests=[],\n"
    "               unused_allowlist_entries=[], notified=False,\n"
    "               notification_delivery_error=None, cache_hit=False)\n"
    "\n"
)


CHECKER_BODY = (
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_sealed_key'})\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log({'fn': 'current_provenance_key'})\n"
    "    return Obj(spec_bundle_hash='sha256:h',\n"
    "               spec_bundle_parts={'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "               gate_versions={'verifier': 'v@1'}, assets=[], drivers=[],\n"
    "               indirect_code={}, testing_hash='sha256:new')\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log({'fn': 'check_provenance'})\n"
    "    return Obj(hit=True, reason=None, verification_report=_V(component_id),\n"
    "               license_scan=_L(component_id), secret_scan=_S(),\n"
    "               environment_changes=[], environment_error=None,\n"
    "               code_changes=[], notes=[])\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log({'fn': 'check_sealed_provenance'})\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
    "            'verification_report': None, 'license_scan': None,\n"
    "            'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

ASSEMBLER_BODY = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log({'fn': 'assemble'})\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h',\n"
    "            'spec': '', 'interface': '', 'constraints': '',\n"
    "            'dependency_interfaces': {}, 'dependency_context': {},\n"
    "            'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None,\n"
    "            'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
    "            'indirect_code': {}, 'testing_hash': 'sha256:new'}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log({'fn': 'assemble_criterion'})\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id,\n"
    "            'covers': 'R-FOO-001', 'criterion_text': '', 'requirement_text': '',\n"
    "            'interface': '', 'glossary': '', 'dependency_interfaces': {},\n"
    "            'testing': '', 'fixtures': {}}\n"
    "\n"
    "def criterion_headers(component_id, repo_root):\n"
    "    _log({'fn': 'criterion_headers'})\n"
    "    return {'AC-FOO-001': H1, 'AC-FOO-002': H2}\n"
)

LOOP_BODY = (
    "def _gen(cid):\n"
    "    return Obj(component_id=cid, spec_bundle_hash='sha256:h', model='m',\n"
    "               prompt_version='v1', cache_hit=False, files={'foo.py': 'x = 1\\n'},\n"
    "               model_call_error=None, refused=None, retry_feedback=None,\n"
    "               mode='single', transcript_sha256=None, turns=1, tool_calls=0,\n"
    "               isolation=None)\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log({'fn': 'make_closures'})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': ''}\n"
    "    return (test_author, judge)\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single',\n"
    "                 max_attempts=3, retry_feedback=None, seed=0, llm_backend=None,\n"
    "                 allow_unisolated_exec=False, on_attempt=None):\n"
    "    snap = sys.stderr.getvalue() if hasattr(sys.stderr, 'getvalue') else None\n"
    "    _log({'fn': 'run_attempts', 'stderr_snapshot': snap})\n"
    "    attempt = {'number': 1, 'outcome': 'passed', 'retry_feedback': [],\n"
    "               'error_category': None, 'surface_ok': True, 'overall': 'pass',\n"
    "               'failed_requirements': [], 'transcript_sha256': None,\n"
    "               'reauthored_tests': []}\n"
    "    return Obj(passed=True, stop_reason='passed', attempts=[attempt],\n"
    "               generation_result=_gen(component_id),\n"
    "               verification_report=_V(component_id),\n"
    "               surface_report=Obj(ok=True, findings=[]))\n"
    "\n"
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
)

VERIFIER_BODY = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
    "    p = Path(repo_root) / 'verification' / 'foo' / 'generated-test' / 'test_ac_foo_002.py'\n"
    "    exists = p.is_file()\n"
    "    mark = False\n"
    "    if exists:\n"
    "        mark = 'OLD_TEST_MARK' in p.read_text(encoding='utf-8').splitlines()\n"
    "    _log({'fn': 'verify', 'test2_exists': exists, 'test2_mark': mark})\n"
    "    return _V(component_id, VERIFY_OVERALL, VERIFY_CRITERIA)\n"
)

LICENSE_BODY = (
    "def scan(component_id, repo_root):\n"
    "    _log({'fn': 'license_scan'})\n"
    "    return _L(component_id)\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ls@1'\n"
)

SECRET_BODY = (
    "def scan(repo_root):\n"
    "    _log({'fn': 'secret_scan'})\n"
    "    return _S()\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log({'fn': 'secret_scan_files'})\n"
    "    r = _S()\n"
    "    r['scope'] = 'precommit'\n"
    "    return r\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return 'ss@1'\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_BODY = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def _get(v, name):\n"
    "    if isinstance(v, dict):\n"
    "        return v.get(name)\n"
    "    return getattr(v, name, None)\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_provenance',\n"
    "          'testing_hash': _get(inputs, 'testing_hash'),\n"
    "          'indirect_code': _get(inputs, 'indirect_code')})\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log({'fn': 'write_sealed_provenance'})\n"
    "    return None\n"
    "\n"
    "def code_files(component_id, repo_root):\n"
    "    return {}\n"
)

TRACKER_BODY = (
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _log({'fn': 'write_attempt_record'})\n"
    "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
    "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "            'generation': {}, 'verification': None}\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
    "                    *, rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {},\n"
    "            'capabilities': {}, 'secret_scan': None, 'not_ready_reasons': [],\n"
    "            'notes': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

REVIEWER_BODY = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log({'fn': 'open_contradictions'})\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [],\n"
    "            'gaps': [], 'writable': {}, 'lint_findings': [], 'proposals': [],\n"
    "            'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(tmp_path, testing_hash, test2_header=H0, verify_overall="pass", verify_criteria=None):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log = tmp_path / "calls.log"
    head = "LOG = " + repr(str(log)) + "\n" + PRELUDE
    consts = "H1 = " + repr(H1) + "\nH2 = " + repr(H2) + "\n"
    vconsts = (
        "VERIFY_OVERALL = " + repr(verify_overall) + "\n"
        + "VERIFY_CRITERIA = " + repr(list(verify_criteria or [])) + "\n"
    )
    gen = repo_root / "gen"
    _write(gen / "provenance-checker" / "provenance_checker.py", head + CHECKER_BODY)
    _write(gen / "spec-bundle-assembler" / "spec_bundle_assembler.py", head + consts + ASSEMBLER_BODY)
    _write(gen / "generation-loop" / "generation_loop.py", head + LOOP_BODY)
    _write(gen / "verifier-orchestrator" / "verifier_orchestrator.py", head + vconsts + VERIFIER_BODY)
    _write(gen / "license-scanner" / "license_scanner.py", head + LICENSE_BODY)
    _write(gen / "secret-scanner" / "secret_scanner.py", head + SECRET_BODY)
    _write(gen / "provenance-writer" / "provenance_writer.py", head + WRITER_BODY)
    _write(gen / "provenance-tracker" / "provenance_tracker.py", head + TRACKER_BODY)
    _write(gen / "spec-reviewer" / "spec_reviewer.py", head + REVIEWER_BODY)

    comp = repo_root / "specs" / "components" / "foo"
    _write(comp / "testing.md", "# Testing foo\n\nNothing special.\n")
    for cid in ("AC-FOO-001", "AC-FOO-002"):
        _write(
            comp / "acceptance" / (cid + ".md"),
            "# " + cid + "\n\nCovers: R-FOO-001\nKind: generated-test\n",
        )

    tests_dir = repo_root / "verification" / "foo" / "generated-test"
    _write(tests_dir / "test_ac_foo_001.py", H1 + "\ndef test_one():\n    assert True\n")
    if test2_header == H0:
        _write(tests_dir / "test_ac_foo_002.py", H0 + "\nOLD_TEST_MARK\n")
    else:
        _write(tests_dir / "test_ac_foo_002.py", test2_header + "\ndef test_two():\n    assert True\n")

    manifest = {
        "model_pin": "m0",
        "prompt_version": "v9",
        "retry_feedback": None,
        "attempts": 2,
        "attempt_history": [{"number": 1, "outcome": "passed"}],
        "generation": {
            "mode": "agentic",
            "generator_version": "g@1",
            "transcript_sha256": None,
            "turns": 4,
            "tool_calls": 7,
            "isolation": "seatbelt",
        },
        "indirect_code": {},
    }
    if testing_hash is not None:
        manifest["testing_hash"] = testing_hash
    _write(gen / "foo" / ".provenance.json", json.dumps(manifest))
    return repo_root, log


def read_log(log):
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_stale_tests_reverified_and_pass(tmp_path, monkeypatch):
    repo_root, log = build(tmp_path, "sha256:old")
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stderr", buf)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    err = buf.getvalue()
    monkeypatch.undo()

    entries = read_log(log)
    names = [e["fn"] for e in entries]

    assert STALE_LINE in err.splitlines()
    assert "make_closures" in names
    assert "verify" in names
    assert names.index("make_closures") < names.index("verify")
    verify_entry = next(e for e in entries if e["fn"] == "verify")
    assert verify_entry["test2_exists"] is True
    assert verify_entry["test2_mark"] is True
    assert field(result, "reverified") is True
    assert field(result, "miss_reason") == "tests stale: AC-FOO-002"
    assert "run_attempts" not in names


def test_stale_tests_fail_fresh_then_regenerate(tmp_path, monkeypatch):
    criteria = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "failed", "expected": 1, "actual": 2},
            "failure_origin": "implementation",
        },
    ]
    repo_root, log = build(tmp_path, "sha256:old", verify_overall="fail", verify_criteria=criteria)
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stderr", buf)
    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")
    err = buf.getvalue()
    monkeypatch.undo()

    entries = read_log(log)
    names = [e["fn"] for e in entries]

    assert FRESH_FAIL_LINE in err.splitlines()
    assert names.count("run_attempts") == 1
    run_entry = next(e for e in entries if e["fn"] == "run_attempts")
    snapshot = run_entry["stderr_snapshot"]
    assert snapshot is not None
    assert FRESH_FAIL_LINE in snapshot.splitlines()
    assert FRESH_FAIL_LINE in list(field(result, "notes"))


def test_stale_tests_reverify_only_refused(tmp_path, monkeypatch):
    repo_root, log = build(tmp_path, "sha256:old")
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stderr", buf)
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, None, reverify_only=True
    )
    monkeypatch.undo()

    names = [e["fn"] for e in read_log(log)]

    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_refused"
    assert field(result, "miss_reason") == "tests stale: AC-FOO-002"
    assert "verify" not in names
    test2 = repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py"
    assert test2.is_file()
    assert "OLD_TEST_MARK" in test2.read_text(encoding="utf-8").splitlines()


def test_absent_testing_hash_none_stale_refreshes_record(tmp_path, monkeypatch):
    repo_root, log = build(tmp_path, None, test2_header=H2)
    buf = io.StringIO()
    monkeypatch.setattr(sys, "stderr", buf)
    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, None, reverify_only=True
    )
    monkeypatch.undo()

    entries = read_log(log)
    names = [e["fn"] for e in entries]

    assert "verify" not in names
    writes = [e for e in entries if e["fn"] == "write_provenance"]
    assert len(writes) == 1
    assert writes[0]["testing_hash"] == "sha256:new"
    assert field(result, "reverified") is True
    assert field(result, "miss_reason") == "testing hash differs"