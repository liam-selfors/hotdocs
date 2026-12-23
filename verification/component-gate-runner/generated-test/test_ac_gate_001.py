# hotdocs-criterion: sha256:4d5e3e57a5e343d76d02034fbbceb0f6e97652c7d14e10f548b2fcb438f8f62f
"""AC-GATE-001: a short-circuiting provenance hit, and a failed-report hit run as a miss."""

import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def verification_report(overall):
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
             "result": "pass" if overall == "pass" else "fail"},
        ],
        "requirement_results": {"R-FOO-001": "pass" if overall == "pass" else "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": overall,
    }


def license_scan(blocked):
    return {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": blocked,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def secret_scan(tag):
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [{"file": "verification/foo/" + tag + ".py", "type": "AWS Access Key"}],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


LOG_HELPER = (
    "import json\n"
    "def _log(name, args):\n"
    "    with open(LOG, 'a') as f:\n"
    "        f.write(json.dumps([name, args], default=repr) + '\\n')\n"
)


def write_module(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = Path(repo_root) / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source)


def header(log_path):
    return "LOG = " + repr(str(log_path)) + "\n" + LOG_HELPER


def build_fakes(repo_root, log_path, hit_report, hit_license, hit_secret, loop_result,
                scan_license, scan_secret):
    h = header(log_path)

    provenance_checker = (
        h
        + "HIT_REPORT = " + repr(hit_report) + "\n"
        + "HIT_LICENSE = " + repr(hit_license) + "\n"
        + "HIT_SECRET = " + repr(hit_secret) + "\n"
        + "class Key:\n"
        + "    def __init__(self):\n"
        + "        self.spec_bundle_hash = " + repr("sha256:k") + "\n"
        + "        self.spec_bundle_parts = " + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + "\n"
        + "        self.gate_versions = " + repr({"verifier": "v@1"}) + "\n"
        + "        self.assets = []\n"
        + "        self.drivers = []\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log('current_sealed_key', [component_id, str(repo_root)])\n"
        + "    return None\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log('current_provenance_key', [component_id, str(repo_root)])\n"
        + "    return Key()\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log('check_provenance', [component_id, spec_bundle_hash, gate_versions, str(repo_root), spec_bundle_parts])\n"
        + "    return {'hit': True, 'reason': None, 'verification_report': HIT_REPORT,\n"
        + "            'license_scan': HIT_LICENSE, 'secret_scan': HIT_SECRET,\n"
        + "            'environment_changes': [], 'environment_error': None, 'code_changes': []}\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log('check_sealed_provenance', [component_id, str(repo_root)])\n"
        + "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
        + "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        + "            'written_at': None}\n"
    )
    write_module(repo_root, "provenance-checker", provenance_checker)

    assembler = (
        h
        + "class PreconditionFailure(Exception):\n"
        + "    pass\n"
        + "def assemble(component_id, repo_root, mode='cold'):\n"
        + "    _log('assemble', [component_id, str(repo_root), mode])\n"
        + "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '',\n"
        + "            'interface': '', 'constraints': '', 'dependency_interfaces': {},\n"
        + "            'dependency_context': {}, 'dependency_usage': {}, 'vars': {}, 'glossary': '',\n"
        + "            'hint_code': None, 'spec_bundle_parts': {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}}\n"
        + "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        + "    _log('assemble_criterion', [component_id, criterion_id, str(repo_root)])\n"
        + "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
        + "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
        + "            'dependency_interfaces': {}, 'testing': '', 'fixtures': {}}\n"
    )
    write_module(repo_root, "spec-bundle-assembler", assembler)

    loop = (
        h
        + "LOOP_RESULT = " + repr(loop_result) + "\n"
        + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
        + "                      'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file',\n"
        + "                      'missing_asset', 'malformed_layout')\n"
        + "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
        + "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
        + "                 on_attempt=None):\n"
        + "    _log('run_attempts', [component_id, str(repo_root), model, mode, max_attempts])\n"
        + "    return LOOP_RESULT\n"
        + "def make_closures(model, seed, repo_root, llm_backend=None):\n"
        + "    _log('make_closures', [model, seed, str(repo_root)])\n"
        + "    def test_author(bundle):\n"
        + "        return {'model_call_error': None, 'file': None}\n"
        + "    def judge(bundle):\n"
        + "        return {'result': 'pass', 'rationale': None}\n"
        + "    return (test_author, judge)\n"
    )
    write_module(repo_root, "generation-loop", loop)

    tracker = (
        h
        + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
        + "    _log('write_attempt_record', [component_id, spec_bundle_hash, str(repo_root)])\n"
        + "    return {'attempt_id': '2026-01-01T00:00:00Z-a1b2c3', 'component_id': component_id,\n"
        + "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
        + "            'generation': {}, 'verification': None}\n"
        + "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
        + "                    rerun_on_env_drift=False, rerun=None):\n"
        + "    _log('check_readiness', [str(repo_root)])\n"
        + "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
        + "            'secret_scan': None, 'not_ready_reasons': []}\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    _log('last_requirement_failures', [component_id, str(repo_root)])\n"
        + "    return []\n"
    )
    write_module(repo_root, "provenance-tracker", tracker)

    verifier = (
        h
        + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        + "DEFAULT_TEST_TIMEOUT = 300.0\n"
        + "REPORT = " + repr(verification_report("pass")) + "\n"
        + "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        + "    _log('verify', [component_id, str(repo_root)])\n"
        + "    return dict(REPORT)\n"
    )
    write_module(repo_root, "verifier-orchestrator", verifier)

    license_scanner = (
        h
        + "RESULT = " + repr(scan_license) + "\n"
        + "def scan(component_id, repo_root):\n"
        + "    _log('license_scan', [component_id, str(repo_root)])\n"
        + "    return RESULT\n"
        + "def gate_version(repo_root):\n"
        + "    _log('license_gate_version', [str(repo_root)])\n"
        + "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
    )
    write_module(repo_root, "license-scanner", license_scanner)

    secret_scanner = (
        h
        + "RESULT = " + repr(scan_secret) + "\n"
        + "class AllowlistInvalidError(Exception):\n"
        + "    pass\n"
        + "def scan(repo_root):\n"
        + "    _log('secret_scan', [str(repo_root)])\n"
        + "    return RESULT\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    _log('secret_scan_files', [str(repo_root)])\n"
        + "    return RESULT\n"
        + "def gate_version(repo_root):\n"
        + "    _log('secret_gate_version', [str(repo_root)])\n"
        + "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        + "def propose(repo_root):\n"
        + "    _log('propose', [str(repo_root)])\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    write_module(repo_root, "secret-scanner", secret_scanner)

    writer = (
        h
        + "class InvalidSealedInputError(Exception):\n"
        + "    pass\n"
        + "def write_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_provenance', [component_id, str(repo_root)])\n"
        + "    return None\n"
        + "def write_sealed_provenance(component_id, inputs, repo_root):\n"
        + "    _log('write_sealed_provenance', [component_id, str(repo_root)])\n"
        + "    return None\n"
        + "def code_files(component_id, repo_root):\n"
        + "    _log('code_files', [component_id, str(repo_root)])\n"
        + "    return {}\n"
    )
    write_module(repo_root, "provenance-writer", writer)

    reviewer = (
        h
        + "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
        + "    _log('check', [list(targets), str(repo_root)])\n"
        + "    return {'targets': list(targets), 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        + "            'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
        + "def glossary_judge(model, llm_backend=None):\n"
        + "    def judge(term, local_text, glossary_text):\n"
        + "        return None\n"
        + "    return judge\n"
        + "def open_contradictions(component_id, repo_root):\n"
        + "    _log('open_contradictions', [component_id, str(repo_root)])\n"
        + "    return []\n"
        + "def main(argv=None):\n"
        + "    return 0\n"
    )
    write_module(repo_root, "spec-reviewer", reviewer)


def read_log(log_path):
    if not Path(log_path).exists():
        return []
    return [json.loads(line) for line in Path(log_path).read_text().splitlines() if line.strip()]


def passing_loop_result():
    return {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
             "surface_ok": True, "overall": "pass", "failed_requirements": [],
             "transcript_sha256": None, "reauthored_tests": []},
        ],
        "generation_result": {
            "component_id": "comp-foo",
            "spec_bundle_hash": "sha256:k",
            "model": "m",
            "prompt_version": "v1",
            "cache_hit": False,
            "files": {"foo.py": "X = 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": verification_report("pass"),
        "surface_report": {"ok": True, "findings": []},
    }


def test_passing_hit_short_circuits(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    hit_report = verification_report("pass")
    build_fakes(repo_root, log_path, hit_report, license_scan(False), secret_scan("hit"),
                passing_loop_result(), license_scan(False), secret_scan("fresh"))

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = read_log(log_path)
    names = [c[0] for c in calls]
    assert "check_provenance" in names, names
    idx = names.index("check_provenance")
    args = calls[idx][1]
    assert args[1] == "sha256:k"
    assert args[2] == {"verifier": "v@1"}
    assert names[idx + 1:] == [], "dependencies called after check_provenance: " + repr(names[idx + 1:])

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == hit_report


def test_failed_report_hit_proceeds_as_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    build_fakes(repo_root, log_path, verification_report("fail"), license_scan(False),
                secret_scan("hit"), passing_loop_result(), license_scan(False),
                secret_scan("fresh"))

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = [c[0] for c in read_log(log_path)]
    assert names.count("run_attempts") == 1, names
    assert field(result, "provenance_hit") is False