# hotdocs-criterion: sha256:9f34dac375124e032f81ba8c31926676ad70f4b43002e5b885f2dd644867420e
"""AC-GATE-006: provenance is written once, after both scans and the attempt
records, with inputs built from the loop's last results and the provenance key;
never when the last generation produced no files or the last verification
report is None (a surface failure)."""

import json
from pathlib import Path

import component_gate_runner


COMPONENT_ID = "comp-foo"
SPEC_BUNDLE_HASH = "sha256:abc123"
SPEC_BUNDLE_PARTS = {"spec": "sha256:5pec", "dependency_code": "sha256:dc0de"}
GATE_VERSIONS = {"verifier": "v@1"}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def jsonable(value):
    return json.loads(json.dumps(value, default=str, sort_keys=True))


def gen_result(files, model_call_error=None):
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "model": "m-test",
        "prompt_version": "v1",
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


def ver_report(overall):
    result = "pass" if overall == "pass" else "fail"
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": result}
        ],
        "requirement_results": {"R-FOO-001": result},
        "interface_drift": False,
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


def attempt(number, outcome, retry_feedback, error_category, surface_ok, overall, failed):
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


LICENSE_RESULT = {
    "component_id": COMPONENT_ID,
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


def prelude(log_path):
    return (
        "import json\n"
        "import os\n"
        "import uuid\n"
        "from pathlib import Path\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "def _log(entry):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry, default=str, sort_keys=True) + '\\n')\n"
        "def _field(value, name):\n"
        "    return value[name] if isinstance(value, dict) else getattr(value, name)\n"
    )


def write_fake(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source, encoding="utf-8")


def build_repo(tmp_path, loop_config):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    pre = prelude(log_path)

    write_fake(repo_root, "provenance-checker", pre + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SPEC_BUNDLE_HASH) + "\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'call': 'current_sealed_key', 'component_id': component_id})\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'call': 'current_provenance_key', 'component_id': component_id})\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'call': 'check_provenance', 'component_id': component_id,\n"
        "          'spec_bundle_hash': spec_bundle_hash, 'gate_versions': gate_versions})\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'call': 'check_sealed_provenance'})\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    write_fake(repo_root, "spec-reviewer", pre + (
        "def open_contradictions(component_id, repo_root):\n"
        "    _log({'call': 'open_contradictions', 'component_id': component_id})\n"
        "    return []\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log({'call': 'check'})\n"
        "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))

    write_fake(repo_root, "spec-bundle-assembler", pre + (
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log({'call': 'assemble', 'component_id': component_id, 'mode': mode})\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_BUNDLE_HASH) + ",\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    write_fake(repo_root, "generation-loop", pre + (
        "CONFIG = " + repr(loop_config) + "\n"
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log({'call': 'run_attempts', 'component_id': component_id})\n"
        "    for i, a in enumerate(CONFIG['attempts']):\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(a, CONFIG['generation_results'][i], CONFIG['verification_reports'][i])\n"
        "    return {'passed': CONFIG['passed'], 'stop_reason': CONFIG['stop_reason'],\n"
        "            'attempts': CONFIG['attempts'],\n"
        "            'generation_result': CONFIG['generation_results'][-1],\n"
        "            'verification_report': CONFIG['verification_reports'][-1],\n"
        "            'surface_report': CONFIG['surface_report']}\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log({'call': 'make_closures'})\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': None}\n"
        "    return (test_author, judge)\n"
    ))

    write_fake(repo_root, "provenance-tracker", pre + (
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log({'call': 'write_attempt_record', 'component_id': component_id,\n"
        "          'spec_bundle_hash': spec_bundle_hash})\n"
        "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        "    d.mkdir(parents=True, exist_ok=True)\n"
        "    attempt_id = '2026-12-20T00:00:00Z-' + uuid.uuid4().hex[:8]\n"
        "    record = {'attempt_id': attempt_id, 'component_id': component_id,\n"
        "              'timestamp': '2026-12-20T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        "              'generation': json.loads(json.dumps(generation_result, default=str)),\n"
        "              'verification': json.loads(json.dumps(verification_report, default=str))}\n"
        "    (d / (attempt_id + '.json')).write_text(json.dumps(record), encoding='utf-8')\n"
        "    return record\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
    ))

    write_fake(repo_root, "verifier-orchestrator", pre + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log({'call': 'verify'})\n"
        "    return " + repr(ver_report("pass")) + "\n"
    ))

    write_fake(repo_root, "license-scanner", pre + (
        "def scan(component_id, repo_root):\n"
        "    _log({'call': 'license_scan', 'component_id': component_id})\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n"
    ))

    write_fake(repo_root, "secret-scanner", pre + (
        "def scan(repo_root):\n"
        "    _log({'call': 'secret_scan'})\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    write_fake(repo_root, "provenance-writer", pre + (
        "KEYS = ('component_id', 'generation_result', 'verification_report', 'license_scan_result',\n"
        "        'secret_scan_result', 'provenance_hit', 'attempts', 'attempt_history',\n"
        "        'gate_versions', 'spec_bundle_parts')\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    seen = {}\n"
        "    for k in KEYS:\n"
        "        try:\n"
        "            seen[k] = _field(inputs, k)\n"
        "        except (KeyError, AttributeError):\n"
        "            seen[k] = '<absent>'\n"
        "    _log({'call': 'write_provenance', 'component_id': component_id,\n"
        "          'repo_root': str(repo_root), 'inputs': seen,\n"
        "          'attempts_type': type(seen['attempts']).__name__,\n"
        "          'provenance_hit_type': type(seen['provenance_hit']).__name__})\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log({'call': 'write_sealed_provenance'})\n"
        "    return None\n"
    ))

    return repo_root, log_path


def read_log(log_path):
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def calls_named(entries, name):
    return [i for i, e in enumerate(entries) if e["call"] == name]


def test_provenance_written_once_after_scans_with_loop_results(tmp_path):
    gens = [gen_result({"foo.py": "x = 1\n"}), gen_result({"foo.py": "x = 2\n"})]
    vers = [ver_report("fail"), ver_report("pass")]
    attempts = [
        attempt(1, "verification_failed", [], None, True, "fail", ["R-FOO-001"]),
        attempt(2, "passed", ["R-FOO-001"], None, True, "pass", []),
    ]
    config = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": attempts,
        "generation_results": gens,
        "verification_reports": vers,
        "surface_report": {"ok": True, "findings": []},
    }
    repo_root, log_path = build_repo(tmp_path, config)

    attempts_dir = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    attempts_dir.mkdir(parents=True)
    for i in range(3):
        name = "2026-01-01T00:00:0" + str(i) + "Z-old" + str(i)
        old = {"attempt_id": name, "component_id": COMPONENT_ID,
               "timestamp": "2026-01-01T00:00:0" + str(i) + "Z",
               "spec_bundle_hash": "sha256:old", "generation": gen_result({"foo.py": "old\n"}),
               "verification": ver_report("fail")}
        (attempts_dir / (name + ".json")).write_text(json.dumps(old), encoding="utf-8")
    assert len(list(attempts_dir.iterdir())) == 3

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    entries = read_log(log_path)
    wp = calls_named(entries, "write_provenance")
    assert len(wp) == 1, entries
    lic = calls_named(entries, "license_scan")
    sec = calls_named(entries, "secret_scan")
    war = calls_named(entries, "write_attempt_record")
    assert lic and sec, entries
    assert len(war) == 2, entries
    assert wp[0] > max(lic) and wp[0] > max(sec), entries
    assert wp[0] > max(war), entries
    assert len(list(attempts_dir.iterdir())) == 5

    call = entries[wp[0]]
    assert call["component_id"] == COMPONENT_ID
    inputs = call["inputs"]
    assert inputs["gate_versions"] == GATE_VERSIONS
    assert inputs["provenance_hit"] is False
    assert call["provenance_hit_type"] == "bool"
    assert inputs["attempts"] == 2
    assert call["attempts_type"] == "int"
    assert inputs["attempt_history"] == jsonable(attempts)
    assert inputs["generation_result"] == jsonable(gens[-1])
    assert inputs["verification_report"] == jsonable(vers[-1])
    assert inputs["license_scan_result"] == jsonable(LICENSE_RESULT)
    assert inputs["secret_scan_result"] == jsonable(SECRET_RESULT)


def test_no_provenance_when_last_generation_has_no_files(tmp_path):
    error = {"category": "network", "message": "down"}
    gens = [gen_result({}, model_call_error=error)]
    attempts = [attempt(1, "generation_failed", [], "network", None, None, [])]
    config = {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": attempts,
        "generation_results": gens,
        "verification_reports": [None],
        "surface_report": None,
    }
    repo_root, log_path = build_repo(tmp_path, config)

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    entries = read_log(log_path)
    assert calls_named(entries, "run_attempts"), entries
    assert calls_named(entries, "write_provenance") == [], entries


def test_no_provenance_on_surface_failure(tmp_path):
    surface = {"ok": False,
               "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}]}
    gens = [gen_result({"foo.py": "x = 1\n"})]
    attempts = [attempt(1, "surface_failed", [], None, False, None, [])]
    config = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": attempts,
        "generation_results": gens,
        "verification_reports": [None],
        "surface_report": surface,
    }
    repo_root, log_path = build_repo(tmp_path, config)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    entries = read_log(log_path)
    assert calls_named(entries, "run_attempts"), entries
    assert calls_named(entries, "write_provenance") == [], entries
    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    assert jsonable(field(result, "surface_report")) == jsonable(surface)