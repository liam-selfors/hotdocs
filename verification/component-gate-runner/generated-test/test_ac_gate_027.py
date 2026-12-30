# hotdocs-criterion: sha256:17a7dc617e55d1424eeeff5451366fb8cf0ad442b25f0b92804d370eb7343796
import io
import json
import sys
from pathlib import Path

import component_gate_runner


H1 = "# hotdocs-criterion: sha256:" + "1" * 64
H2 = "# hotdocs-criterion: sha256:" + "2" * 64
H0 = "# hotdocs-criterion: sha256:" + "0" * 64

STALE_LINE = (
    "comp-foo: tests stale (AC-FOO-002): testing.md or a file on its Uses: "
    "line changed since the record; authoring them again"
)
FRESH_FAIL_LINE = (
    "comp-foo: freshly authored tests fail against the committed code: "
    "AC-FOO-002; regenerating"
)

ABSENT = object()


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_v(overall="pass", criteria=None, requirement_results=None):
    return {
        "component_id": "comp-foo",
        "criteria": criteria if criteria is not None else [],
        "requirement_results": requirement_results if requirement_results is not None else {},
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
        "overall": overall,
    }


def make_l():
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


def make_s():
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


def make_hit():
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_v(),
        "license_scan": make_l(),
        "secret_scan": make_s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def make_loop_result():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {
                "number": 1,
                "outcome": "passed",
                "retry_feedback": [],
                "error_category": None,
                "surface_ok": True,
                "overall": "pass",
                "failed_requirements": [],
                "transcript_sha256": None,
                "reauthored_tests": [],
            }
        ],
        "generation_result": {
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
        },
        "verification_report": make_v(),
        "surface_report": {"ok": True, "findings": []},
    }


def prelude(log_path):
    return (
        "import copy\n"
        "import json\n"
        "import os\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry, default=repr) + '\\n')\n"
    )


def write_module(repo_root, slug, module, log_path, body):
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(prelude(log_path) + body, encoding="utf-8")


def read_log(log_path):
    if not log_path.exists():
        return []
    out = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


class StderrRecorder(io.StringIO):
    def __init__(self, log_path):
        super().__init__()
        self._log_path = str(log_path)

    def write(self, s):
        with open(self._log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"call": "stderr", "text": s}) + "\n")
        return super().write(s)

    def flush(self):
        return None


def stderr_lines(entries):
    text = "".join(e["text"] for e in entries if e["call"] == "stderr")
    return text.splitlines()


def build_repo(tmp_path, testing_hash, test2_first_line, verify_report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    comp_dir = repo_root / "specs" / "components" / "foo"
    (comp_dir / "acceptance").mkdir(parents=True)
    (comp_dir / "testing.md").write_text("# Testing foo\n\nSome guidance.\n", encoding="utf-8")
    for cid in ("AC-FOO-001", "AC-FOO-002"):
        (comp_dir / "acceptance" / (cid + ".md")).write_text(
            "# " + cid + "\n\nCovers: R-FOO-001\nKind: generated-test\n", encoding="utf-8"
        )

    test_dir = repo_root / "verification" / "foo" / "generated-test"
    test_dir.mkdir(parents=True)
    (test_dir / "test_ac_foo_001.py").write_text(
        H1 + "\n" + "def test_one():\n    assert True\n", encoding="utf-8"
    )
    (test_dir / "test_ac_foo_002.py").write_text(
        test2_first_line + "\n" + "OLD_TEST_MARK\n" + "def test_two():\n    assert True\n",
        encoding="utf-8",
    )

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
    if testing_hash is not ABSENT:
        manifest["testing_hash"] = testing_hash
    gen_foo = repo_root / "gen" / "foo"
    gen_foo.mkdir(parents=True)
    (gen_foo / ".provenance.json").write_text(json.dumps(manifest), encoding="utf-8")

    write_module(
        repo_root, "provenance-checker", "provenance_checker", log_path,
        "HIT = " + repr(make_hit()) + "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:new'\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance', 'component_id': component_id})\n"
        "    return copy.deepcopy(HIT)\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance', 'component_id': component_id})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )

    headers = {"AC-FOO-001": H1, "AC-FOO-002": H2}
    write_module(
        repo_root, "spec-bundle-assembler", "spec_bundle_assembler", log_path,
        "HEADERS = " + repr(headers) + "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble', 'component_id': component_id, 'mode': mode})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:h', 'spec': '',\n"
        "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'},\n"
        "            'indirect_code': {}, 'testing_hash': 'sha256:new'}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log({'call': 'assemble_criterion', 'criterion_id': criterion_id})\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    _log({'call': 'criterion_headers', 'component_id': component_id})\n"
        "    return dict(HEADERS)\n"
    )

    write_module(
        repo_root, "generation-loop", "generation_loop", log_path,
        "LOOP = " + repr(make_loop_result()) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "    'missing_asset', 'malformed_layout')\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures', 'model': model, 'seed': seed})\n"
        "    def test_author(bundle):\n"
        "        _log({'call': 'test_author'})\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        _log({'call': 'judge'})\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log({'call': 'run_attempts', 'component_id': component_id, 'model': model})\n"
        "    return copy.deepcopy(LOOP)\n"
    )

    write_module(
        repo_root, "verifier-orchestrator", "verifier_orchestrator", log_path,
        "REPORT = " + repr(verify_report) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    p = os.path.join(str(repo_root), 'verification', 'foo', 'generated-test', 'test_ac_foo_002.py')\n"
        "    exists = os.path.isfile(p)\n"
        "    has_mark = False\n"
        "    if exists:\n"
        "        with open(p, encoding='utf-8') as f:\n"
        "            has_mark = 'OLD_TEST_MARK' in f.read()\n"
        "    _log({'call': 'verify', 'component_id': component_id, 'mutate': mutate,\n"
        "          'judge': judge is not None, 'test_author': test_author is not None,\n"
        "          'exists': exists, 'has_mark': has_mark})\n"
        "    return copy.deepcopy(REPORT)\n"
    )

    write_module(
        repo_root, "license-scanner", "license_scanner", log_path,
        "RESULT = " + repr(make_l()) + "\n"
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan', 'component_id': component_id})\n"
        "    return copy.deepcopy(RESULT)\n"
        "def gate_version(repo_root):\n"
        "    return 'ls@1'\n"
    )

    write_module(
        repo_root, "secret-scanner", "secret_scanner", log_path,
        "RESULT = " + repr(make_s()) + "\n"
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return copy.deepcopy(RESULT)\n"
        "def scan_files(paths, repo_root=None):\n"
        "    r = copy.deepcopy(RESULT)\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )

    write_module(
        repo_root, "provenance-writer", "provenance_writer", log_path,
        "def _get(v, name):\n"
        "    return v.get(name) if isinstance(v, dict) else getattr(v, name, None)\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_provenance', 'component_id': component_id,\n"
        "          'testing_hash': _get(inputs, 'testing_hash'),\n"
        "          'indirect_code': _get(inputs, 'indirect_code')})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance', 'component_id': component_id})\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    )

    write_module(
        repo_root, "provenance-tracker", "provenance_tracker", log_path,
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record', 'component_id': component_id})\n"
        "    return {'attempt_id': '2026-01-01T00:00:00Z-aaaaaa', 'component_id': component_id,\n"
        "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "            'generation': {}, 'verification': None}\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': [], 'notes': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )

    write_module(
        repo_root, "spec-reviewer", "spec_reviewer", log_path,
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions', 'component_id': component_id})\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    )

    return repo_root, log_path


def calls(entries, name):
    return [e for e in entries if e["call"] == name]


def index_of(entries, name):
    for i, e in enumerate(entries):
        if e["call"] == name:
            return i
    return None


def read_second_test(repo_root):
    return (repo_root / "verification" / "foo" / "generated-test" / "test_ac_foo_002.py").read_text(
        encoding="utf-8"
    )


def test_stale_tests_reverified_and_pass(tmp_path, monkeypatch):
    repo_root, log_path = build_repo(tmp_path, "sha256:old", H0, make_v(overall="pass"))
    monkeypatch.setattr(sys, "stderr", StderrRecorder(log_path))

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    entries = read_log(log_path)
    assert STALE_LINE in stderr_lines(entries)

    i_closures = index_of(entries, "make_closures")
    i_verify = index_of(entries, "verify")
    assert i_closures is not None
    assert i_verify is not None
    assert i_closures < i_verify

    v = calls(entries, "verify")[0]
    assert v["exists"] is True
    assert v["has_mark"] is True

    assert field(result, "reverified") is True
    assert field(result, "miss_reason") == "tests stale: AC-FOO-002"
    assert calls(entries, "run_attempts") == []


def test_stale_tests_fail_fresh_then_regenerate(tmp_path, monkeypatch):
    criteria = [
        {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"},
        {
            "id": "AC-FOO-002",
            "covers": "R-FOO-001",
            "kind": "generated-test",
            "result": "fail",
            "failure_detail": {"message": "assertion failed", "expected": 1, "actual": 2},
            "failure_origin": "implementation",
        },
    ]
    report = make_v(overall="fail", criteria=criteria, requirement_results={"R-FOO-001": "fail"})
    repo_root, log_path = build_repo(tmp_path, "sha256:old", H0, report)
    monkeypatch.setattr(sys, "stderr", StderrRecorder(log_path))

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    entries = read_log(log_path)
    i_run = index_of(entries, "run_attempts")
    assert i_run is not None
    assert FRESH_FAIL_LINE in stderr_lines(entries[:i_run])
    assert len(calls(entries, "run_attempts")) == 1
    assert FRESH_FAIL_LINE in list(field(result, "notes"))


def test_stale_tests_reverify_only_refused(tmp_path, monkeypatch):
    repo_root, log_path = build_repo(tmp_path, "sha256:old", H0, make_v(overall="pass"))
    monkeypatch.setattr(sys, "stderr", StderrRecorder(log_path))

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, None, reverify_only=True
    )

    entries = read_log(log_path)
    assert field(result, "blocked") is True
    assert field(result, "block_reason") == "reverify_refused"
    assert field(result, "miss_reason") == "tests stale: AC-FOO-002"
    assert calls(entries, "verify") == []
    assert "OLD_TEST_MARK" in read_second_test(repo_root)


def test_no_stale_tests_absent_testing_hash_refreshes_record(tmp_path, monkeypatch):
    repo_root, log_path = build_repo(tmp_path, ABSENT, H2, make_v(overall="pass"))
    monkeypatch.setattr(sys, "stderr", StderrRecorder(log_path))

    result = component_gate_runner.run_component_gates(
        "comp-foo", repo_root, None, reverify_only=True
    )

    entries = read_log(log_path)
    assert calls(entries, "verify") == []
    writes = calls(entries, "write_provenance")
    assert len(writes) == 1
    assert writes[0]["testing_hash"] == "sha256:new"
    assert field(result, "reverified") is True
    assert field(result, "miss_reason") == "testing hash differs"