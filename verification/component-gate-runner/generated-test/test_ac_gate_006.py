# hotdocs-criterion: sha256:a5777ed3223ccd4c49cc16ee7c35faa31bdffb4fb996b779a3ba4a82a5a789c8
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-foo"

GATE_VERSIONS = {"verifier": "v@1"}
SPEC_BUNDLE_HASH = "sha256:" + "a" * 64
SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}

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


def _gen(files, model_call_error=None, marker="g"):
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": SPEC_BUNDLE_HASH,
        "model": "m-test",
        "prompt_version": "v1-" + marker,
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


def _vr(overall, marker):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test",
             "result": "pass" if overall == "pass" else "fail"},
        ],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: " + marker],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def _attempt(number, outcome, error_category=None, surface_ok=None, overall=None,
             failed=None, retry_feedback=None):
    return {
        "number": number,
        "outcome": outcome,
        "retry_feedback": retry_feedback or [],
        "error_category": error_category,
        "surface_ok": surface_ok,
        "overall": overall,
        "failed_requirements": failed or [],
        "transcript_sha256": None,
        "reauthored_tests": [],
    }


def _prelude(log_path):
    return (
        "import json\n"
        "from pathlib import Path\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "def _log(fn, **kw):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps({'fn': fn, 'args': kw}, default=repr) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module + ".py")).write_text(source, encoding="utf-8")


def _build_repo(repo_root, log_path, per_attempt, loop_result):
    pre = _prelude(log_path)

    # Spec corpus for the component (read only for R-GATE-015's criteria).
    comp_dir = repo_root / "specs" / "components" / "foo"
    (comp_dir / "requirements").mkdir(parents=True, exist_ok=True)
    (comp_dir / "acceptance").mkdir(parents=True, exist_ok=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n# Foo\n\n## Purpose\n\nFoo.\n",
        encoding="utf-8",
    )
    (comp_dir / "requirements" / "R-FOO-001.md").write_text(
        "# R-FOO-001\n\n**R-FOO-001** - foo MUST work.\n", encoding="utf-8"
    )
    (comp_dir / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen it works\n```\n",
        encoding="utf-8",
    )

    _write(repo_root, "provenance-checker", pre + (
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr(SPEC_BUNDLE_HASH) + "\n"
        "        self.spec_bundle_parts = " + repr(SPEC_BUNDLE_PARTS) + "\n"
        "        self.gate_versions = " + repr(GATE_VERSIONS) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key', component_id=component_id)\n"
        "    return None\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key', component_id=component_id)\n"
        "    return _Key()\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance', component_id=component_id, gate_versions=gate_versions)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': [],\n"
        "            'environment_error': None, 'code_changes': []}\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance', component_id=component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'owners': None,\n"
        "            'source_hash': None, 'written_at': None}\n"
    ))

    _write(repo_root, "spec-bundle-assembler", pre + (
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    _log('assemble', component_id=component_id, mode=mode)\n"
        "    return {'component_id': component_id, 'spec_bundle_hash': " + repr(SPEC_BUNDLE_HASH) + ",\n"
        "            'spec': 'spec', 'interface': 'iface', 'constraints': '',\n"
        "            'dependency_interfaces': {}, 'dependency_context': {}, 'dependency_usage': {},\n"
        "            'vars': {}, 'glossary': '', 'hint_code': None,\n"
        "            'spec_bundle_parts': " + repr(SPEC_BUNDLE_PARTS) + "}\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    _log('assemble_criterion', component_id=component_id, criterion_id=criterion_id)\n"
        "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': 'R-FOO-001',\n"
        "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        "            'dependency_interfaces': {}, 'testing': ''}\n"
    ))

    _write(repo_root, "generation-loop", pre + (
        "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        "                      'missing_asset', 'malformed_layout')\n"
        "PER_ATTEMPT = " + repr(per_attempt) + "\n"
        "LOOP = " + repr(loop_result) + "\n"
        "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        "                 on_attempt=None):\n"
        "    _log('run_attempts', component_id=component_id)\n"
        "    for i, entry in enumerate(LOOP['attempts']):\n"
        "        gen, vr = PER_ATTEMPT[i]\n"
        "        if on_attempt is not None:\n"
        "            on_attempt(entry, gen, vr)\n"
        "    return LOOP\n"
        "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        "    _log('make_closures')\n"
        "    def test_author(bundle):\n"
        "        return {'model_call_error': None, 'file': None}\n"
        "    def judge(bundle):\n"
        "        return {'result': 'pass', 'rationale': ''}\n"
        "    return (test_author, judge)\n"
    ))

    _write(repo_root, "provenance-tracker", pre + (
        "import uuid\n"
        "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        "    _log('write_attempt_record', component_id=component_id)\n"
        "    d = Path(repo_root) / '.hotdocs' / 'attempts' / component_id\n"
        "    d.mkdir(parents=True, exist_ok=True)\n"
        "    ts = '2026-12-22T00:00:00Z'\n"
        "    attempt_id = ts + '-' + uuid.uuid4().hex[:8]\n"
        "    record = {'attempt_id': attempt_id, 'component_id': component_id, 'timestamp': ts,\n"
        "              'spec_bundle_hash': spec_bundle_hash,\n"
        "              'generation': json.loads(json.dumps(generation_result, default=repr)),\n"
        "              'verification': json.loads(json.dumps(verification_report, default=repr))}\n"
        "    (d / (attempt_id.replace(':', '-') + '.json')).write_text(json.dumps(record), encoding='utf-8')\n"
        "    return record\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        "                    rerun_on_env_drift=False, rerun=None):\n"
        "    _log('check_readiness')\n"
        "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        "            'secret_scan': None, 'not_ready_reasons': []}\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n"
    ))

    _write(repo_root, "verifier-orchestrator", pre + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify', component_id=component_id)\n"
        "    return " + repr(_vr("pass", "verify")) + "\n"
    ))

    _write(repo_root, "license-scanner", pre + (
        "def scan(component_id, repo_root):\n"
        "    _log('license_scan', component_id=component_id)\n"
        "    return " + repr(LICENSE_RESULT) + "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(LICENSE_RESULT["gate_version"]) + "\n"
    ))

    _write(repo_root, "secret-scanner", pre + (
        "class AllowlistInvalidError(Exception):\n"
        "    pass\n"
        "def scan(repo_root):\n"
        "    _log('secret_scan')\n"
        "    return " + repr(SECRET_RESULT) + "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('secret_scan_files')\n"
        "    r = dict(" + repr(SECRET_RESULT) + ")\n"
        "    r['scope'] = 'precommit'\n"
        "    return r\n"
        "def gate_version(repo_root):\n"
        "    return " + repr(SECRET_RESULT["gate_version"]) + "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    ))

    _write(repo_root, "provenance-writer", pre + (
        "class MissingInputError(Exception):\n"
        "    pass\n"
        "class InvalidSealedInputError(Exception):\n"
        "    pass\n"
        "def write_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_provenance', component_id=component_id, inputs=inputs)\n"
        "    return None\n"
        "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        "    _log('write_sealed_provenance', component_id=component_id)\n"
        "    return None\n"
        "def code_files(component_id, repo_root):\n"
        "    return {}\n"
    ))

    _write(repo_root, "spec-reviewer", pre + (
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        "    _log('spec_check')\n"
        "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
        "def open_contradictions(component_id, repo_root):\n"
        "    _log('open_contradictions', component_id=component_id)\n"
        "    return []\n"
        "def main(argv=None):\n"
        "    return 0\n"
    ))


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _seed_earlier_attempts(repo_root):
    d = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    d.mkdir(parents=True, exist_ok=True)
    for i in range(3):
        name = "2026-01-0" + str(i + 1) + "T00-00-00Z-old" + str(i) + ".json"
        (d / name).write_text(json.dumps({"attempt_id": "old" + str(i)}), encoding="utf-8")


def test_passing_loop_writes_provenance_once_after_scans(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    gen1 = _gen({"foo.py": "x = 1\n"}, marker="one")
    vr1 = _vr("fail", "one")
    gen2 = _gen({"foo.py": "x = 2\n"}, marker="two")
    vr2 = _vr("pass", "two")
    attempts = [
        _attempt(1, "verification_failed", surface_ok=True, overall="fail", failed=["R-FOO-001"]),
        _attempt(2, "passed", surface_ok=True, overall="pass", retry_feedback=["R-FOO-001"]),
    ]
    loop = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": attempts,
        "generation_result": gen2,
        "verification_report": vr2,
        "surface_report": {"ok": True, "findings": []},
    }
    _build_repo(repo_root, log_path, [[gen1, vr1], [gen2, vr2]], loop)
    _seed_earlier_attempts(repo_root)

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    calls = _read_log(log_path)
    names = [c["fn"] for c in calls]

    assert names.count("write_attempt_record") == 2
    assert len(list((repo_root / ".hotdocs" / "attempts" / COMPONENT_ID).iterdir())) == 5

    assert names.count("write_provenance") == 1, names
    wp = names.index("write_provenance")
    assert "license_scan" in names and "secret_scan" in names
    assert names.index("license_scan") < wp
    assert names.index("secret_scan") < wp
    assert max(i for i, n in enumerate(names) if n == "write_attempt_record") < wp

    inputs = calls[wp]["args"]["inputs"]
    assert field(inputs, "gate_versions") == {"verifier": "v@1"}
    assert field(inputs, "provenance_hit") is False
    assert field(inputs, "attempts") == 2
    assert field(inputs, "attempt_history") == attempts
    assert field(inputs, "generation_result") == gen2
    assert field(inputs, "verification_report") == vr2
    assert field(inputs, "license_scan_result") == LICENSE_RESULT
    assert field(inputs, "secret_scan_result") == SECRET_RESULT


def test_generation_failed_without_files_writes_no_provenance(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    gen = _gen({}, model_call_error={"category": "network", "message": "down"}, marker="err")
    attempts = [_attempt(1, "generation_failed", error_category="network")]
    loop = {
        "passed": False,
        "stop_reason": "not_retried",
        "attempts": attempts,
        "generation_result": gen,
        "verification_report": None,
        "surface_report": None,
    }
    _build_repo(repo_root, log_path, [[gen, None]], loop)
    _seed_earlier_attempts(repo_root)

    component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    names = [c["fn"] for c in _read_log(log_path)]
    assert "run_attempts" in names
    assert "write_provenance" not in names


def test_surface_failure_writes_no_provenance_and_reports_surface(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    gen = _gen({"foo.py": "x = 1\n"}, marker="surf")
    surface = {"ok": False, "findings": [{"kind": "asset_error", "message": "static/a.js: no interface file"}]}
    attempts = [_attempt(1, "surface_failed", surface_ok=False)]
    loop = {
        "passed": False,
        "stop_reason": "max_attempts",
        "attempts": attempts,
        "generation_result": gen,
        "verification_report": None,
        "surface_report": surface,
    }
    _build_repo(repo_root, log_path, [[gen, None]], loop)
    _seed_earlier_attempts(repo_root)

    result = component_gate_runner.run_component_gates(COMPONENT_ID, repo_root, "m-test")

    names = [c["fn"] for c in _read_log(log_path)]
    assert "run_attempts" in names
    assert "write_provenance" not in names
    assert field(result, "block_reason") == "surface_check_failed"
    assert field(result, "verification") is None
    assert field(result, "surface_report") == surface