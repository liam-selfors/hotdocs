# hotdocs-criterion: sha256:3829d41480f6502080979a0db0f8b86443d11839c049bd5983f439f1c8fac83a
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-foo"

GATE_VERSIONS = {"verifier": "v@1"}
SPEC_BUNDLE_HASH = "sha256:abc123"
SPEC_BUNDLE_PARTS = {"spec": "sha256:s1", "dependency_code": "sha256:d1"}

LICENSE_RESULT = {
    "component_id": "comp-foo",
    "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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

SECRET_RESULT = {
    "scope": "full",
    "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
    "flagged": False,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}


def _gen_result(files, model_call_error=None):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "model": "m-test",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": files,
        "model_call_error": model_call_error,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def _ver_report(overall):
    result = "pass" if overall == "pass" else "fail"
    criterion = {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": result}
    if result == "fail":
        criterion["failure_detail"] = {"message": "x equals 1 failed", "expected": 1, "actual": 2}
        criterion["failure_origin"] = "implementation"
    return {
        "component_id": "comp-foo",
        "criteria": [criterion],
        "requirement_results": {"R-FOO-001": result},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a < b -> a >= b"],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _attempt(number, outcome, retry_feedback, error_category, surface_ok, overall, failed):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": retry_feedback,
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": failed,
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


LOG_PRELUDE = (
    "import json\n"
    "import os\n"
    "from pathlib import Path\n"
    "\n"
    "def _log(name, payload):\n"
    "    entry = {'call': name}\n"
    "    entry.update(payload)\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps(entry, sort_keys=True, default=repr) + '\\n')\n"
    "\n"
)


CHECKER_SRC = (
    "class ProvenanceKey:\n"
    "    def __init__(self):\n"
    "        self.spec_bundle_hash = SPEC_BUNDLE_HASH\n"
    "        self.spec_bundle_parts = dict(SPEC_BUNDLE_PARTS)\n"
    "        self.gate_versions = dict(GATE_VERSIONS)\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "    def __getitem__(self, name):\n"
    "        return getattr(self, name)\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    _log('current_sealed_key', {'component_id': component_id})\n"
    "    return None\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    _log('current_provenance_key', {'component_id': component_id})\n"
    "    return ProvenanceKey()\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    _log('check_provenance', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash,\n"
    "                              'gate_versions': gate_versions})\n"
    "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    _log('check_sealed_provenance', {'component_id': component_id})\n"
    "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
    "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
    "            'written_at': None}\n"
)

REVIEWER_SRC = (
    "def open_contradictions(component_id, repo_root):\n"
    "    _log('open_contradictions', {'component_id': component_id})\n"
    "    return []\n"
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
    "    _log('spec_check', {})\n"
    "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [], 'writable': {},\n"
    "            'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    return lambda term, local_text, glossary_text: None\n"
    "\n"
    "def main(argv=None):\n"
    "    return 0\n"
)

ASSEMBLER_SRC = (
    "class PreconditionFailure(Exception):\n"
    "    pass\n"
    "\n"
    "def assemble(component_id, repo_root, mode='cold'):\n"
    "    _log('assemble', {'component_id': component_id, 'mode': mode})\n"
    "    return {'component_id': component_id, 'spec_bundle_hash': SPEC_BUNDLE_HASH, 'spec': 'spec text',\n"
    "            'interface': 'interface text', 'constraints': '', 'dependency_interfaces': {},\n"
    "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
    "            'hint_code': None, 'spec_bundle_parts': dict(SPEC_BUNDLE_PARTS)}\n"
    "\n"
    "def assemble_criterion(component_id, criterion_id, repo_root):\n"
    "    _log('assemble_criterion', {'component_id': component_id, 'criterion_id': criterion_id})\n"
    "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
    "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
    "            'dependency_interfaces': {}, 'testing': ''}\n"
)

LOOP_SRC = (
    "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
    "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
    "                      'missing_asset', 'malformed_layout')\n"
    "\n"
    "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
    "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
    "                 on_attempt=None):\n"
    "    _log('run_attempts', {'component_id': component_id, 'model': model})\n"
    "    for attempt, gen, ver in zip(LOOP_RESULT['attempts'], ATTEMPT_RESULTS, ATTEMPT_REPORTS):\n"
    "        if on_attempt is not None:\n"
    "            on_attempt(attempt, gen, ver)\n"
    "    return LOOP_RESULT\n"
    "\n"
    "def make_closures(model, seed, repo_root, llm_backend=None):\n"
    "    _log('make_closures', {})\n"
    "    def test_author(bundle):\n"
    "        return {'model_call_error': None, 'file': None}\n"
    "    def judge(bundle):\n"
    "        return {'result': 'pass', 'rationale': None}\n"
    "    return (test_author, judge)\n"
)

TRACKER_SRC = (
    "_COUNTER = [0]\n"
    "\n"
    "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
    "    _COUNTER[0] += 1\n"
    "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
    "    d.mkdir(parents=True, exist_ok=True)\n"
    "    n = len(list(d.iterdir()))\n"
    "    name = '2026-12-21T00:00:0' + str(_COUNTER[0]) + 'Z-new' + str(n) + '.json'\n"
    "    record = {'attempt_id': name[:-5], 'component_id': component_id,\n"
    "              'timestamp': '2026-12-21T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
    "              'generation': generation_result, 'verification': verification_report}\n"
    "    (d / name).write_text(json.dumps(record, default=repr))\n"
    "    _log('write_attempt_record', {'component_id': component_id, 'spec_bundle_hash': spec_bundle_hash})\n"
    "    return record\n"
    "\n"
    "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
    "                    rerun_on_env_drift=False, rerun=None):\n"
    "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
    "            'secret_scan': None, 'not_ready_reasons': []}\n"
    "\n"
    "def last_requirement_failures(component_id, repo_root):\n"
    "    return []\n"
)

VERIFIER_SRC = (
    "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
    "DEFAULT_TEST_TIMEOUT = 300.0\n"
    "\n"
    "def verify(component_id, repo_root, judge=None, test_author=None):\n"
    "    _log('verify', {'component_id': component_id})\n"
    "    return VERIFY_REPORT\n"
)

LICENSE_SRC = (
    "def scan(component_id, repo_root):\n"
    "    _log('license_scan', {'component_id': component_id})\n"
    "    return LICENSE_RESULT\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return LICENSE_RESULT['gate_version']\n"
)

SECRET_SRC = (
    "def scan(repo_root):\n"
    "    _log('secret_scan', {})\n"
    "    return SECRET_RESULT\n"
    "\n"
    "def scan_files(paths, repo_root=None):\n"
    "    _log('secret_scan_files', {})\n"
    "    return SECRET_RESULT\n"
    "\n"
    "def gate_version(repo_root):\n"
    "    return SECRET_RESULT['gate_version']\n"
    "\n"
    "class AllowlistInvalidError(Exception):\n"
    "    pass\n"
    "\n"
    "def propose(repo_root):\n"
    "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
)

WRITER_SRC = (
    "class InvalidSealedInputError(Exception):\n"
    "    pass\n"
    "\n"
    "class MissingInputError(Exception):\n"
    "    pass\n"
    "\n"
    "def write_provenance(component_id, inputs, repo_root):\n"
    "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
    "    count = len(list(d.iterdir())) if d.is_dir() else 0\n"
    "    plain = {}\n"
    "    for k in inputs:\n"
    "        plain[k] = inputs[k]\n"
    "    _log('write_provenance', {'component_id': component_id, 'inputs': plain,\n"
    "                              'attempt_files': count})\n"
    "    return None\n"
    "\n"
    "def write_sealed_provenance(component_id, inputs, repo_root):\n"
    "    _log('write_sealed_provenance', {'component_id': component_id})\n"
    "    return None\n"
)


def _write_module(repo_root, slug, header, body):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(header + LOG_PRELUDE + body)


def _setup(base, loop_result, attempt_results, attempt_reports):
    repo_root = base / "repo"
    repo_root.mkdir(parents=True)
    log = base / "calls.log"
    log.write_text("")
    consts = (
        "LOG = " + repr(str(log)) + "\n"
        + "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        + "SPEC_BUNDLE_PARTS = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + "LICENSE_RESULT = " + repr(LICENSE_RESULT) + "\n"
        + "SECRET_RESULT = " + repr(SECRET_RESULT) + "\n"
        + "VERIFY_REPORT = " + repr(_ver_report("pass")) + "\n"
        + "LOOP_RESULT = " + repr(loop_result) + "\n"
        + "ATTEMPT_RESULTS = " + repr(attempt_results) + "\n"
        + "ATTEMPT_REPORTS = " + repr(attempt_reports) + "\n"
    )
    _write_module(repo_root, "provenance-checker", consts, CHECKER_SRC)
    _write_module(repo_root, "spec-reviewer", consts, REVIEWER_SRC)
    _write_module(repo_root, "spec-bundle-assembler", consts, ASSEMBLER_SRC)
    _write_module(repo_root, "generation-loop", consts, LOOP_SRC)
    _write_module(repo_root, "provenance-tracker", consts, TRACKER_SRC)
    _write_module(repo_root, "verifier-orchestrator", consts, VERIFIER_SRC)
    _write_module(repo_root, "license-scanner", consts, LICENSE_SRC)
    _write_module(repo_root, "secret-scanner", consts, SECRET_SRC)
    _write_module(repo_root, "provenance-writer", consts, WRITER_SRC)
    return repo_root, log


def _calls(log):
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def test_provenance_written_once_after_scans_on_passing_miss(tmp_path):
    gen1 = _gen_result({"foo.py": "x = 1\n"})
    ver1 = _ver_report("fail")
    gen2 = _gen_result({"foo.py": "x = 2\n"})
    ver2 = _ver_report("pass")
    attempts = [
        _attempt(1, "verification_failed", [], None, True, "fail", ["R-FOO-001"]),
        _attempt(2, "passed", ["R-FOO-001"], None, True, "pass", []),
    ]
    surface = {"ok": True, "findings": []}
    loop_result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": attempts,
        "generation_result": gen2,
        "verification_report": ver2,
        "surface_report": surface,
    }
    repo_root, log = _setup(tmp_path, loop_result, [gen1, gen2], [ver1, ver2])

    attempts_dir = repo_root / ".hotdocs" / "attempts" / "comp-foo"
    attempts_dir.mkdir(parents=True)
    for i in range(3):
        (attempts_dir / ("2025-01-01T00:00:0" + str(i) + "Z-old" + str(i) + ".json")).write_text("{}")
    assert len(list(attempts_dir.iterdir())) == 3

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    calls = _calls(log)
    names = [c["call"] for c in calls]

    assert names.count("write_provenance") == 1, names
    wp_index = names.index("write_provenance")

    assert "license_scan" in names and "secret_scan" in names, names
    assert names.index("license_scan") < wp_index, names
    assert names.index("secret_scan") < wp_index, names
    record_indices = [i for i, n in enumerate(names) if n == "write_attempt_record"]
    assert len(record_indices) == 2, names
    assert all(i < wp_index for i in record_indices), names

    wp = calls[wp_index]
    assert wp["component_id"] == COMPONENT_ID
    inputs = wp["inputs"]
    assert inputs["gate_versions"] == {"verifier": "v@1"}
    assert inputs["provenance_hit"] is False
    assert inputs["attempts"] == 2
    assert wp["attempt_files"] == 5
    assert inputs["attempt_history"] == attempts
    assert inputs["generation_result"] == gen2
    assert inputs["verification_report"] == ver2
    assert inputs["license_scan_result"] == LICENSE_RESULT
    assert inputs["secret_scan_result"] == SECRET_RESULT


def test_no_provenance_when_last_generation_has_no_files(tmp_path):
    error = {"category": "network", "message": "down"}
    gen = _gen_result({}, model_call_error=error)
    attempts = [_attempt(1, "generation_failed", [], "network", None, None, [])]
    loop_result = {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": attempts,
        "generation_result": gen,
        "verification_report": None,
        "surface_report": None,
    }
    repo_root, log = _setup(tmp_path, loop_result, [gen], [None])

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    names = [c["call"] for c in _calls(log)]
    assert "run_attempts" in names, names
    assert "write_provenance" not in names, names


def test_no_provenance_on_surface_failure(tmp_path):
    gen = _gen_result({"foo.py": "x = 1\n"})
    surface = {
        "ok": False,
        "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}],
    }
    attempts = [_attempt(1, "surface_failed", [], None, False, None, [])]
    loop_result = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": attempts,
        "generation_result": gen,
        "verification_report": None,
        "surface_report": surface,
    }
    repo_root, log = _setup(tmp_path, loop_result, [gen], [None])

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    names = [c["call"] for c in _calls(log)]
    assert "run_attempts" in names, names
    assert "write_provenance" not in names, names

    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    returned_surface = field(result, "surface_report")
    assert field(returned_surface, "ok") is False
    assert field(returned_surface, "findings") == surface["findings"]
    assert returned_surface == surface