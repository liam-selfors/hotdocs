# hotdocs-criterion: sha256:e3eea223558853dac4911121a33e02341c2170fd2e4616f4fbba2247b7830b8f
"""AC-TRACK-026: R-TRACK-022 reruns a hit whose manifest's indirect_code differs."""

import json
from pathlib import Path

import provenance_tracker


DASH = "\u2014"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENTS = {
    "build": ["comp-conv", "comp-other"],
    "conv": ["comp-ledger-pipe"],
    "ledger-pipe": ["comp-ledger"],
    "ledger": [],
    "other": [],
}

BUILD_INDIRECT = {"ledger-pipe": "sha256:p", "ledger": "sha256:new"}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_report(overall, criteria):
    return {
        "component_id": "comp-build",
        "criteria": criteria,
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
        "overall": overall,
    }


def failing_criterion(n):
    return {
        "id": "AC-BUILD-00" + str(n),
        "covers": "R-BUILD-00" + str(n),
        "kind": "generated-test",
        "result": "fail",
        "failure_detail": {"message": "check " + str(n) + " failed", "expected": 1, "actual": 2},
        "failure_origin": "implementation",
    }


def criterion(n, result, kind="generated-test"):
    return {
        "id": "AC-BUILD-00" + str(n),
        "covers": "R-BUILD-00" + str(n),
        "kind": kind,
        "result": result,
    }


def build_corpus(repo_root):
    for slug, deps in COMPONENTS.items():
        text = (
            "---\n"
            "id: comp-" + slug + "\n"
            "title: " + slug.capitalize() + "\n"
            "status: draft\n"
            "owners: [pipeline-team]\n"
            "depends_on: [" + ", ".join(deps) + "]\n"
            "---\n"
            "\n"
            "# " + slug.capitalize() + "\n"
            "\n"
            "A fixture component.\n"
        )
        write(repo_root / "specs" / "components" / slug / "component.md", text)


def write_provenance_checker(repo_root):
    keys = {"comp-" + slug: ({}, "sha256:e") for slug in COMPONENTS}
    keys["comp-build"] = (BUILD_INDIRECT, "sha256:t")
    lines = [
        "KEYS = " + repr(keys),
        "",
        "class ProvenanceKey:",
        "    def __init__(self, indirect_code, testing_hash):",
        "        self.spec_bundle_hash = 'sha256:h'",
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}",
        "        self.gate_versions = {'verifier': 'v@1'}",
        "        self.assets = []",
        "        self.drivers = []",
        "        self.indirect_code = dict(indirect_code)",
        "        self.testing_hash = testing_hash",
        "",
        "def _v(component_id):",
        "    return {'component_id': component_id, 'criteria': [], 'requirement_results': {},",
        "            'interface_drift': False, 'interface_drift_findings': [],",
        "            'mutation_score': 1.0, 'mutation_error': None, 'mutation_threshold': 0.8,",
        "            'mutation_mutants': 10, 'mutation_killed': 10, 'mutation_survivors': [],",
        "            'assets': [], 'drivers': [], 'containment': 'contained by the caller',",
        "            'overall': 'pass'}",
        "",
        "def _l(component_id):",
        "    return {'component_id': component_id, 'gate_version': 'ls@1', 'evaluated': False,",
        "            'reason': 'no-reference-corpus', 'similarity_score': None,",
        "            'block_threshold': None, 'blocked': False, 'matches': [], 'notified': False,",
        "            'notification_delivery_error': None, 'cache_hit': False}",
        "",
        "def _s():",
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],",
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],",
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}",
        "",
        "def current_sealed_key(component_id, repo_root):",
        "    return None",
        "",
        "def current_provenance_key(component_id, repo_root):",
        "    ic, th = KEYS.get(component_id, ({}, 'sha256:e'))",
        "    return ProvenanceKey(ic, th)",
        "",
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):",
        "    return {'hit': True, 'reason': None, 'verification_report': _v(component_id),",
        "            'license_scan': _l(component_id), 'secret_scan': _s(),",
        "            'environment_changes': [], 'environment_error': None,",
        "            'code_changes': [], 'notes': []}",
        "",
        "def check_sealed_provenance(component_id, repo_root):",
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',",
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,",
        "            'owners': None, 'source_hash': None, 'written_at': None}",
        "",
    ]
    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", "\n".join(lines))


def write_secret_scanner(repo_root, log):
    lines = [
        "LOG = " + repr(str(log)),
        "",
        "def scan(repo_root):",
        "    with open(LOG, 'a', encoding='utf-8') as f:",
        "        f.write(str(repo_root) + '\\n')",
        "    return {'scope': 'full', 'gate_version': 'ss@1', 'flagged': False, 'matches': [],",
        "            'allowed': [], 'digests': [], 'unused_allowlist_entries': [],",
        "            'notified': False, 'notification_delivery_error': None, 'cache_hit': False}",
        "",
        "def gate_version(repo_root):",
        "    return 'ss@1'",
        "",
    ]
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", "\n".join(lines))


def write_verifier(repo_root, log, report):
    lines = [
        "import json",
        "",
        "LOG = " + repr(str(log)),
        "REPORT = " + repr(report),
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'",
        "DEFAULT_TEST_TIMEOUT = 300.0",
        "",
        "class VerificationReport:",
        "    def __init__(self, data):",
        "        self._data = data",
        "        for k, v in data.items():",
        "            setattr(self, k, v)",
        "",
        "    def to_dict(self):",
        "        return json.loads(json.dumps(self._data))",
        "",
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):",
        "    record = {'component_id': component_id, 'repo_root': str(repo_root),",
        "              'judge': repr(judge), 'test_author': repr(test_author),",
        "              'mutate': repr(mutate)}",
        "    with open(LOG, 'a', encoding='utf-8') as f:",
        "        f.write(json.dumps(record) + '\\n')",
        "    return VerificationReport(json.loads(json.dumps(REPORT)))",
        "",
    ]
    write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", "\n".join(lines))


def run_scenario(tmp_path, manifest, report):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True)
    repo_root.mkdir(parents=True)
    build_corpus(repo_root)
    write_provenance_checker(repo_root)
    write_secret_scanner(repo_root, logs / "scan.log")
    verify_log = logs / "verify.log"
    write_verifier(repo_root, verify_log, report)
    write(repo_root / "gen" / "build" / ".provenance.json", json.dumps(manifest, indent=2))

    result = provenance_tracker.check_readiness(repo_root)

    calls = []
    if verify_log.exists():
        for line in verify_log.read_text(encoding="utf-8").splitlines():
            if line.strip():
                calls.append(json.loads(line))
    return repo_root, result, calls


def test_differing_ledger_failing_rerun_is_not_ready(tmp_path):
    report = make_report("fail", [failing_criterion(1), failing_criterion(2)])
    manifest = {
        "testing_hash": "sha256:t",
        "indirect_code": {"ledger-pipe": "sha256:p", "ledger": "sha256:old"},
    }
    repo_root, result, calls = run_scenario(tmp_path, manifest, report)

    assert len(calls) == 1
    call = calls[0]
    assert call["component_id"] == "comp-build"
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert call["mutate"] == "False"
    assert call["judge"] == "None"
    assert call["test_author"] == "None"

    assert field(result, "ready") is False
    expected_reason = (
        "comp-build: 2 tests fail; ledger, reached through conv, ledger-pipe, "
        "changed its code since the record " + DASH + " hotdocs generate "
        "--reverify-only comp-build settles it once they pass"
    )
    assert list(field(result, "not_ready_reasons")) == [expected_reason]

    components = field(result, "components")
    entry = field(components, "comp-build") if not isinstance(components, dict) else components["comp-build"]
    assert field(entry, "rerun") == {"verification_report": report}


def test_passing_rerun_with_skipped_is_ready_with_note(tmp_path):
    report = make_report("pass", [criterion(1, "pass"), criterion(2, "skipped", kind="llm-judge")])
    manifest = {
        "testing_hash": "sha256:t",
        "indirect_code": {"ledger-pipe": "sha256:p", "ledger": "sha256:old"},
    }
    _, result, calls = run_scenario(tmp_path, manifest, report)

    assert len(calls) == 1
    assert field(result, "ready") is True
    assert list(field(result, "not_ready_reasons")) == []
    assert list(field(result, "notes")) == [
        "comp-build: ready on a rerun of its committed tests; 1 criteria "
        "that need a model were not run (D437)"
    ]


def test_manifest_without_indirect_code_is_rerun_and_noted(tmp_path):
    report = make_report("pass", [criterion(1, "pass"), criterion(2, "pass")])
    manifest = {"testing_hash": "sha256:t"}
    _, result, calls = run_scenario(tmp_path, manifest, report)

    assert len(calls) == 1
    assert calls[0]["component_id"] == "comp-build"
    assert field(result, "ready") is True
    assert list(field(result, "notes")) == [
        "1 records predate indirect dependency hashes; hotdocs generate "
        "--reverify-only --all-stale refreshes them without a model"
    ]


def test_equal_indirect_code_never_calls_verify(tmp_path):
    report = make_report("fail", [failing_criterion(1)])
    manifest = {"testing_hash": "sha256:t", "indirect_code": dict(BUILD_INDIRECT)}
    _, result, calls = run_scenario(tmp_path, manifest, report)

    assert calls == []
    assert field(result, "ready") is True