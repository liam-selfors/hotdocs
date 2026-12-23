# hotdocs-criterion: sha256:f112229c33c34ed48b03c181a7d8eaacd0b7b0306a045088bd649c14e23b834c
import json
from pathlib import Path

import component_gate_runner


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _prelude(slug, log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "SLUG = " + repr(slug) + "\n"
        "def _log(name, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(json.dumps({'fn': SLUG + '.' + name, 'kwargs': kwargs}, default=str) + '\\n')\n"
    )


def _write(repo_root, slug, source):
    module_name = slug.replace("-", "_")
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / (module_name + ".py")).write_text(source)


VERIFICATION_PASS = {
    "component_id": "comp-foo",
    "criteria": [{"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "generated-test", "result": "pass"}],
    "requirement_results": {"R-FOO-001": "pass"},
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
    "overall": "pass",
}

LICENSE_SCAN = {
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

SECRET_SCAN = {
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


def _build_repo(tmp_path, check_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    log_path.write_text("")

    comp = repo_root / "specs" / "components" / "foo"
    (comp / "acceptance").mkdir(parents=True)
    (comp / "requirements").mkdir(parents=True)
    (comp / "component.md").write_text(
        "---\nid: comp-foo\ntitle: Foo\nstatus: draft\nowners: [team]\n---\n\n# Foo\n"
    )
    (comp / "requirements" / "R-FOO-001.md").write_text("# R-FOO-001\n\n**R-FOO-001** — foo MUST work.\n")
    (comp / "acceptance" / "AC-FOO-001.md").write_text(
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: generated-test\n"
    )

    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:k",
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
    loop_result = {
        "passed": True,
        "stop_reason": "passed",
        "attempts": [
            {"number": 1, "outcome": "passed", "retry_feedback": [], "error_category": None,
             "surface_ok": True, "overall": "pass", "failed_requirements": [],
             "transcript_sha256": None, "reauthored_tests": []}
        ],
        "generation_result": generation_result,
        "verification_report": VERIFICATION_PASS,
        "surface_report": {"ok": True, "findings": []},
    }

    _write(repo_root, "provenance-checker",
           _prelude("provenance-checker", log_path)
           + "class _Key:\n"
           "    def __init__(self):\n"
           "        self.spec_bundle_hash = 'sha256:k'\n"
           "        self.spec_bundle_parts = {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}\n"
           "        self.gate_versions = {'verifier': 'v@1'}\n"
           "        self.assets = []\n"
           "        self.drivers = []\n"
           "def current_sealed_key(component_id, repo_root):\n"
           "    _log('current_sealed_key', component_id=component_id)\n"
           "    return None\n"
           "def current_provenance_key(component_id, repo_root):\n"
           "    _log('current_provenance_key', component_id=component_id)\n"
           "    return _Key()\n"
           "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
           "    _log('check_provenance', component_id=component_id, spec_bundle_hash=spec_bundle_hash,\n"
           "         gate_versions=gate_versions, spec_bundle_parts=spec_bundle_parts)\n"
           "    return " + repr(check_result) + "\n"
           "def check_sealed_provenance(component_id, repo_root):\n"
           "    _log('check_sealed_provenance')\n"
           "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed', 'verification_report': None,\n"
           "            'license_scan': None, 'secret_scan': None, 'owners': None, 'source_hash': None, 'written_at': None}\n")

    _write(repo_root, "spec-bundle-assembler",
           _prelude("spec-bundle-assembler", log_path)
           + "class PreconditionFailure(Exception):\n"
           "    pass\n"
           "def assemble(component_id, repo_root, mode='cold'):\n"
           "    _log('assemble', component_id=component_id, mode=mode)\n"
           "    return {'component_id': component_id, 'spec_bundle_hash': 'sha256:k', 'spec': '', 'interface': '',\n"
           "            'constraints': '', 'dependency_interfaces': {}, 'dependency_context': {},\n"
           "            'dependency_usage': {}, 'vars': {}, 'glossary': '', 'hint_code': None,\n"
           "            'spec_bundle_parts': {'spec': 'sha256:1', 'dependency_code': 'sha256:2'}}\n"
           "def assemble_criterion(component_id, criterion_id, repo_root):\n"
           "    _log('assemble_criterion')\n"
           "    return {'component_id': component_id, 'criterion_id': criterion_id, 'covers': '',\n"
           "            'criterion_text': '', 'requirement_text': '', 'interface': '', 'glossary': '',\n"
           "            'dependency_interfaces': {}, 'testing': ''}\n")

    _write(repo_root, "generation-loop",
           _prelude("generation-loop", log_path)
           + "RETRIED_CATEGORIES = ('truncated_response', 'missing_module', 'empty_response',\n"
           "    'agent_budget_exhausted', 'agent_unfinished', 'undecodable_file', 'missing_asset', 'malformed_layout')\n"
           "def run_attempts(component_id, bundle, repo_root, model, *, mode='single', max_attempts=3,\n"
           "                 retry_feedback=None, seed=0, llm_backend=None, allow_unisolated_exec=False,\n"
           "                 on_attempt=None):\n"
           "    _log('run_attempts', component_id=component_id, model=model, mode=mode, max_attempts=max_attempts)\n"
           "    return " + repr(loop_result) + "\n"
           "def make_closures(model, seed, repo_root, llm_backend=None):\n"
           "    _log('make_closures')\n"
           "    def test_author(bundle):\n"
           "        return {'model_call_error': None, 'file': None}\n"
           "    def judge(bundle):\n"
           "        return {'result': 'pass', 'rationale': ''}\n"
           "    return (test_author, judge)\n")

    _write(repo_root, "provenance-tracker",
           _prelude("provenance-tracker", log_path)
           + "def write_attempt_record(component_id, generation_result, verification_report, spec_bundle_hash, repo_root):\n"
           "    _log('write_attempt_record', component_id=component_id)\n"
           "    return {'attempt_id': '2026-01-01T00:00:00Z-a', 'component_id': component_id,\n"
           "            'timestamp': '2026-01-01T00:00:00Z', 'spec_bundle_hash': spec_bundle_hash,\n"
           "            'generation': {}, 'verification': None}\n"
           "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *,\n"
           "                    rerun_on_env_drift=False, rerun=None):\n"
           "    _log('check_readiness')\n"
           "    return {'scope': 'whole-corpus', 'ready': True, 'components': {}, 'capabilities': {},\n"
           "            'secret_scan': None, 'not_ready_reasons': []}\n"
           "def last_requirement_failures(component_id, repo_root):\n"
           "    _log('last_requirement_failures')\n"
           "    return []\n")

    _write(repo_root, "verifier-orchestrator",
           _prelude("verifier-orchestrator", log_path)
           + "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
           "DEFAULT_TEST_TIMEOUT = 300.0\n"
           "def verify(component_id, repo_root, judge=None, test_author=None):\n"
           "    _log('verify', component_id=component_id)\n"
           "    return " + repr(VERIFICATION_PASS) + "\n")

    _write(repo_root, "license-scanner",
           _prelude("license-scanner", log_path)
           + "def scan(component_id, repo_root):\n"
           "    _log('scan', component_id=component_id)\n"
           "    return " + repr(LICENSE_SCAN) + "\n"
           "def gate_version(repo_root):\n"
           "    _log('gate_version')\n"
           "    return 'license_scanner@4.0.0-no-reference-corpus'\n")

    _write(repo_root, "secret-scanner",
           _prelude("secret-scanner", log_path)
           + "def scan(repo_root):\n"
           "    _log('scan')\n"
           "    return " + repr(SECRET_SCAN) + "\n"
           "def scan_files(paths, repo_root=None):\n"
           "    _log('scan_files')\n"
           "    return " + repr(SECRET_SCAN) + "\n"
           "def gate_version(repo_root):\n"
           "    _log('gate_version')\n"
           "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
           "def propose(repo_root):\n"
           "    _log('propose')\n"
           "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n")

    _write(repo_root, "provenance-writer",
           _prelude("provenance-writer", log_path)
           + "class InvalidSealedInputError(Exception):\n"
           "    pass\n"
           "class MissingInputError(Exception):\n"
           "    pass\n"
           "def write_provenance(component_id, inputs, repo_root):\n"
           "    _log('write_provenance', component_id=component_id)\n"
           "    return None\n"
           "def write_sealed_provenance(component_id, inputs, repo_root):\n"
           "    _log('write_sealed_provenance', component_id=component_id)\n"
           "    return None\n"
           "def code_files(component_id, repo_root):\n"
           "    _log('code_files', component_id=component_id)\n"
           "    return {}\n")

    _write(repo_root, "spec-reviewer",
           _prelude("spec-reviewer", log_path)
           + "def open_contradictions(component_id, repo_root):\n"
           "    _log('open_contradictions', component_id=component_id)\n"
           "    return []\n"
           "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False, fresh=False):\n"
           "    _log('check')\n"
           "    return {'targets': targets, 'criteria_checked': [], 'findings': [], 'gaps': [], 'writable': {},\n"
           "            'lint_findings': [], 'proposals': [], 'cached': [], 'degraded': False}\n"
           "def glossary_judge(model, llm_backend=None):\n"
           "    def judge(term, local_text, glossary_text):\n"
           "        return None\n"
           "    return judge\n"
           "def main(argv=None):\n"
           "    return 0\n")

    return repo_root, log_path


def _read_log(log_path):
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _hit(overall):
    report = dict(VERIFICATION_PASS)
    report["overall"] = overall
    return {
        "hit": True,
        "reason": None,
        "verification_report": report,
        "license_scan": LICENSE_SCAN,
        "secret_scan": SECRET_SCAN,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
    }


def test_passing_hit_short_circuits(tmp_path):
    check_result = _hit("pass")
    repo_root, log_path = _build_repo(tmp_path, check_result)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    calls = _read_log(log_path)
    names = [c["fn"] for c in calls]
    assert "provenance-checker.check_provenance" in names, names
    idx = names.index("provenance-checker.check_provenance")
    check_call = calls[idx]["kwargs"]
    assert check_call["spec_bundle_hash"] == "sha256:k"
    assert check_call["gate_versions"] == {"verifier": "v@1"}
    assert names[idx + 1:] == [], names

    assert field(result, "provenance_hit") is True
    assert field(result, "blocked") is False
    assert field(result, "verification") == check_result["verification_report"]


def test_failing_hit_proceeds_as_miss(tmp_path):
    check_result = _hit("fail")
    repo_root, log_path = _build_repo(tmp_path, check_result)

    result = component_gate_runner.run_component_gates("comp-foo", repo_root, "m")

    names = [c["fn"] for c in _read_log(log_path)]
    assert names.count("generation-loop.run_attempts") == 1, names
    assert field(result, "provenance_hit") is False