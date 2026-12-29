# hotdocs-criterion: sha256:f9651e37871bad70b411f8245879f1d0f0408da6ef2f817d50b5aa4da712bfda
"""AC-TRACK-026: a hit whose committed manifest's indirect_code differs from
its ProvenanceKey's is run again by verifier-orchestrator's verify, with
mutate=False and no model (R-TRACK-022, D462)."""

import json
from pathlib import Path

import provenance_tracker


DASH = "\u2014"
ABSENT = object()

BUILD_INDIRECT = {"ledger-pipe": "sha256:p", "ledger": "sha256:new"}

COMPONENTS = {
    "build": ["comp-conv", "comp-other"],
    "conv": ["comp-ledger-pipe"],
    "ledger-pipe": ["comp-ledger"],
    "ledger": [],
    "other": [],
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_report(criteria, overall):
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
        "failure_detail": {"message": "assertion failed", "expected": 1, "actual": 2},
        "failure_origin": "implementation",
    }


def passing_criterion(n):
    return {
        "id": "AC-BUILD-00" + str(n),
        "covers": "R-BUILD-00" + str(n),
        "kind": "generated-test",
        "result": "pass",
    }


def skipped_criterion(n):
    return {
        "id": "AC-BUILD-00" + str(n),
        "covers": "R-BUILD-00" + str(n),
        "kind": "llm-judge",
        "result": "skipped",
        "rationale": None,
    }


PROVENANCE_CHECKER_BODY = (
    "import json\n"
    "\n"
    "\n"
    "class _Key:\n"
    "    def __init__(self, indirect_code, testing_hash):\n"
    "        self.spec_bundle_hash = 'sha256:h'\n"
    "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
    "        self.gate_versions = {'verifier': 'v@1'}\n"
    "        self.assets = []\n"
    "        self.drivers = []\n"
    "        self.indirect_code = indirect_code\n"
    "        self.testing_hash = testing_hash\n"
    "\n"
    "\n"
    "def _v(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'criteria': [],\n"
    "        'requirement_results': {},\n"
    "        'interface_drift': False,\n"
    "        'interface_drift_findings': [],\n"
    "        'mutation_score': 1.0,\n"
    "        'mutation_error': None,\n"
    "        'mutation_threshold': 0.8,\n"
    "        'mutation_mutants': 10,\n"
    "        'mutation_killed': 10,\n"
    "        'mutation_survivors': [],\n"
    "        'assets': [],\n"
    "        'drivers': [],\n"
    "        'containment': 'contained by the caller',\n"
    "        'overall': 'pass',\n"
    "    }\n"
    "\n"
    "\n"
    "def _l(component_id):\n"
    "    return {\n"
    "        'component_id': component_id,\n"
    "        'gate_version': 'ls@1',\n"
    "        'evaluated': False,\n"
    "        'reason': 'no-reference-corpus',\n"
    "        'similarity_score': None,\n"
    "        'block_threshold': None,\n"
    "        'blocked': False,\n"
    "        'matches': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
    "\n"
    "def _s():\n"
    "    return {\n"
    "        'scope': 'full',\n"
    "        'gate_version': 'ss@1',\n"
    "        'flagged': False,\n"
    "        'matches': [],\n"
    "        'allowed': [],\n"
    "        'digests': [],\n"
    "        'unused_allowlist_entries': [],\n"
    "        'notified': False,\n"
    "        'notification_delivery_error': None,\n"
    "        'cache_hit': False,\n"
    "    }\n"
    "\n"
    "\n"
    "def current_sealed_key(component_id, repo_root):\n"
    "    return None\n"
    "\n"
    "\n"
    "def current_provenance_key(component_id, repo_root):\n"
    "    if component_id == 'comp-build':\n"
    "        return _Key(dict(BUILD_INDIRECT), 'sha256:t')\n"
    "    return _Key({}, 'sha256:e')\n"
    "\n"
    "\n"
    "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
    "    return {\n"
    "        'hit': True,\n"
    "        'reason': None,\n"
    "        'verification_report': _v(component_id),\n"
    "        'license_scan': _l(component_id),\n"
    "        'secret_scan': _s(),\n"
    "        'environment_changes': [],\n"
    "        'environment_error': None,\n"
    "        'code_changes': [],\n"
    "        'notes': [],\n"
    "    }\n"
    "\n"
    "\n"
    "def check_sealed_provenance(component_id, repo_root):\n"
    "    return {\n"
    "        'hit': False,\n"
    "        'sealed': False,\n"
    "        'reason': 'not_sealed',\n"
    "        'verification_report': None,\n"
    "        'license_scan': None,\n"
    "        'secret_scan': None,\n"
    "        'owners': None,\n"
    "        'source_hash': None,\n"
    "        'written_at': None,\n"
    "    }\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_repo(tmp_path, manifest_indirect, report):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    verify_log = logs / "verify.log"
    scan_log = logs / "scan.log"
    report_file = logs / "report.json"
    report_file.write_text(json.dumps(report), encoding="utf-8")

    for slug, deps in COMPONENTS.items():
        write(
            repo_root / "specs" / "components" / slug / "component.md",
            "---\n"
            + "id: comp-" + slug + "\n"
            + "title: " + slug + " component\n"
            + "status: draft\n"
            + "owners: [pipeline-team]\n"
            + "depends_on: [" + ", ".join(deps) + "]\n"
            + "---\n\n"
            + "# " + slug + "\n\nA fixture component.\n",
        )

    write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        "BUILD_INDIRECT = " + repr(BUILD_INDIRECT) + "\n" + PROVENANCE_CHECKER_BODY,
    )

    write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        "LOG = " + repr(str(scan_log)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n",
    )

    write(
        repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py",
        "import json\n"
        "\n"
        "LOG = " + repr(str(verify_log)) + "\n"
        "REPORT = " + repr(str(report_file)) + "\n"
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None, *, mutate=True):\n"
        "    entry = {\n"
        "        'component_id': component_id,\n"
        "        'repo_root': str(repo_root),\n"
        "        'judge_is_none': judge is None,\n"
        "        'test_author_is_none': test_author is None,\n"
        "        'mutate': repr(mutate),\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "    with open(REPORT, encoding='utf-8') as f:\n"
        "        return json.load(f)\n",
    )

    manifest = {"testing_hash": "sha256:t"}
    if manifest_indirect is not ABSENT:
        manifest["indirect_code"] = manifest_indirect
    write(repo_root / "gen" / "build" / ".provenance.json", json.dumps(manifest))

    return repo_root, verify_log


def verify_calls(verify_log):
    if not verify_log.exists():
        return []
    return [
        json.loads(line)
        for line in verify_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_changed_indirect_code_failing_rerun_is_not_ready(tmp_path):
    report = make_report([failing_criterion(1), failing_criterion(2)], "fail")
    repo_root, verify_log = build_repo(
        tmp_path, {"ledger-pipe": "sha256:p", "ledger": "sha256:old"}, report
    )

    result = provenance_tracker.check_readiness(repo_root)

    calls = verify_calls(verify_log)
    assert len(calls) == 1
    call = calls[0]
    assert call["component_id"] == "comp-build"
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert call["mutate"] == "False"
    assert call["judge_is_none"] is True
    assert call["test_author_is_none"] is True

    assert field(result, "ready") is False
    assert list(field(result, "not_ready_reasons")) == [
        "comp-build: 2 tests fail; ledger, reached through conv, ledger-pipe, "
        "changed its code since the record " + DASH + " hotdocs generate "
        "--reverify-only comp-build settles it once they pass"
    ]
    entry = field(field(result, "components"), "comp-build") \
        if not isinstance(field(result, "components"), dict) \
        else field(result, "components")["comp-build"]
    assert field(entry, "rerun") == {"verification_report": report}


def test_changed_indirect_code_passing_rerun_with_skipped_is_ready_with_note(tmp_path):
    report = make_report([passing_criterion(1), skipped_criterion(2)], "pass")
    repo_root, verify_log = build_repo(
        tmp_path, {"ledger-pipe": "sha256:p", "ledger": "sha256:old"}, report
    )

    result = provenance_tracker.check_readiness(repo_root)

    assert len(verify_calls(verify_log)) == 1
    assert field(result, "ready") is True
    assert list(field(result, "not_ready_reasons")) == []
    assert list(field(result, "notes")) == [
        "comp-build: ready on a rerun of its committed tests; 1 criteria "
        "that need a model were not run (D437)"
    ]


def test_manifest_without_indirect_code_passing_rerun_notes_predating_record(tmp_path):
    report = make_report([passing_criterion(1), passing_criterion(2)], "pass")
    repo_root, verify_log = build_repo(tmp_path, ABSENT, report)

    result = provenance_tracker.check_readiness(repo_root)

    calls = verify_calls(verify_log)
    assert len(calls) == 1
    assert calls[0]["component_id"] == "comp-build"
    assert field(result, "ready") is True
    assert list(field(result, "notes")) == [
        "1 records predate indirect dependency hashes; hotdocs generate "
        "--reverify-only refreshes them without a model"
    ]


def test_manifest_indirect_code_equal_to_key_never_calls_verify(tmp_path):
    report = make_report([failing_criterion(1)], "fail")
    repo_root, verify_log = build_repo(tmp_path, dict(BUILD_INDIRECT), report)

    result = provenance_tracker.check_readiness(repo_root)

    assert verify_calls(verify_log) == []
    assert field(result, "ready") is True