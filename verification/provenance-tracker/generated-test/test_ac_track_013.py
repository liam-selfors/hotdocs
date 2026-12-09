# hotdocs-criterion: sha256:f7b899dc0ef9b5340e94cce668f90d344d2290bfe6991e7caff2f68f467db304
"""AC-TRACK-013: sealed components are checked by check_sealed_provenance alone.

Covers: R-TRACK-009
"""

import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SEALED_HIT = {
    "hit": True,
    "sealed": True,
    "reason": None,
    "verification_report": {"overall": "pass"},
    "license_scan": None,
    "secret_scan": None,
    "owners": ["pipeline-team"],
    "source_hash": "sha256:" + "0123456789abcdef" * 4,
    "written_at": "2026-11-02T00:00:00Z",
}

SEALED_MISS_SOURCE_CHANGED = {
    "hit": False,
    "sealed": True,
    "reason": "source_changed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "owners": None,
    "source_hash": None,
    "written_at": None,
}

PLAIN_HIT = {
    "hit": True,
    "reason": None,
    "verification_report": {
        "component_id": "comp-plain",
        "criteria": [
            {"id": "AC-PLAIN-001", "covers": "R-PLAIN-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-PLAIN-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "assets": [],
        "drivers": [],
        "overall": "pass",
    },
    "license_scan": {
        "component_id": "comp-plain",
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.1,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    },
    "secret_scan": {
        "scope": "full",
        "gate_version": "secret_scanner@0.0.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    },
    "environment_changes": [],
}

CLEAN_SCAN = {"flagged": False, "matches": []}
FLAGGED_SCAN = {
    "flagged": True,
    "matches": [{"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}],
}

PROVENANCE_CHECKER_BODY = '''
import json


def _log(name, *args):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps([name] + [str(a) for a in args]) + "\\n")


def _copy(value):
    return json.loads(json.dumps(value))


class _SealedKey:
    def __init__(self, owners, source_path, source_hash, verifier_version):
        self.owners = owners
        self.source_path = source_path
        self.source_hash = source_hash
        self.verifier_version = verifier_version


class _ProvenanceKey:
    def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):
        self.spec_bundle_hash = spec_bundle_hash
        self.spec_bundle_parts = spec_bundle_parts
        self.gate_versions = gate_versions
        self.assets = assets
        self.drivers = drivers


def current_sealed_key(component_id, repo_root):
    _log("current_sealed_key", component_id, repo_root)
    if component_id == "comp-seal":
        return _SealedKey(
            ["pipeline-team"],
            "legacy/seal/",
            "sha256:" + "0123456789abcdef" * 4,
            "verifier-orchestrator@2.0.0",
        )
    return None


def check_sealed_provenance(component_id, repo_root):
    _log("check_sealed_provenance", component_id, repo_root)
    return _copy(SEALED_RESULT)


def current_provenance_key(component_id, repo_root):
    _log("current_provenance_key", component_id, repo_root)
    return _ProvenanceKey(
        KEY_HASH,
        {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64},
        dict(GATE_VERSIONS),
        [{"kind": "python", "path": ".", "definition_sha256": None,
          "adapter_sha256": "sha256:" + "d" * 64,
          "versions": {"python": "3.12.4"}, "lockfile_sha256": None}],
        [],
    )


def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):
    _log("check_provenance", component_id, spec_bundle_hash,
         json.dumps(gate_versions, sort_keys=True), repo_root)
    return _copy(PLAIN_RESULT)
'''

SECRET_SCANNER_BODY = '''

def scan(repo_root):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(str(repo_root) + "\\n")
    return json.loads(json.dumps(RESULT))
'''

GATE_RUNNER_BODY = '''
with open(LOG, "a", encoding="utf-8") as f:
    f.write("loaded\\n")


def run_gates(*args, **kwargs):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("run_gates\\n")
    return None
'''

KEY_HASH = "sha256:" + "a" * 64
GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build(tmp_path, sealed_result, scan_result):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    prov_log = logs / "provenance_checker.log"
    scan_log = logs / "secret_scanner.log"
    gate_log = logs / "component_gate_runner.log"

    _write(
        repo_root / "specs" / "components" / "seal" / "component.md",
        "---\n"
        "id: comp-seal\n"
        "title: Sealed Fixture\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/seal/\n"
        "---\n\n# comp-seal\n\nA sealed fixture component.\n",
    )
    _write(
        repo_root / "specs" / "components" / "plain" / "component.md",
        "---\n"
        "id: comp-plain\n"
        "title: Plain Fixture\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n\n# comp-plain\n\nA non-sealed fixture component.\n",
    )

    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        "LOG = " + repr(str(prov_log)) + "\n"
        + "SEALED_RESULT = " + repr(sealed_result) + "\n"
        + "PLAIN_RESULT = " + repr(PLAIN_HIT) + "\n"
        + "KEY_HASH = " + repr(KEY_HASH) + "\n"
        + "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        + PROVENANCE_CHECKER_BODY,
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        "import json\n"
        + "LOG = " + repr(str(scan_log)) + "\n"
        + "RESULT = " + repr(scan_result) + "\n"
        + SECRET_SCANNER_BODY,
    )
    _write(
        repo_root / "gen" / "component-gate-runner" / "component_gate_runner.py",
        "LOG = " + repr(str(gate_log)) + "\n" + GATE_RUNNER_BODY,
    )
    return repo_root, prov_log, scan_log, gate_log


def _calls(prov_log):
    if not prov_log.exists():
        return []
    out = []
    for line in prov_log.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def _components_called(calls, name):
    return sorted(set(c[1] for c in calls if c[0] == name))


def test_sealed_hit_and_plain_hit_is_ready_and_routes_by_sealed_key(tmp_path):
    repo_root, prov_log, scan_log, gate_log = _build(tmp_path, SEALED_HIT, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True, field(report, "not_ready_reasons")

    calls = _calls(prov_log)
    assert _components_called(calls, "check_sealed_provenance") == ["comp-seal"]
    assert _components_called(calls, "check_provenance") == ["comp-plain"]
    assert _components_called(calls, "current_provenance_key") == ["comp-plain"]

    # check_provenance received the key's values unchanged
    cp = [c for c in calls if c[0] == "check_provenance"]
    assert cp
    for c in cp:
        assert c[2] == KEY_HASH
        assert json.loads(c[3]) == GATE_VERSIONS

    components = field(report, "components")
    assert components["comp-seal"] == SEALED_HIT

    assert not gate_log.exists(), "component-gate-runner must never be loaded"


def test_sealed_miss_reports_exact_reason(tmp_path):
    repo_root, prov_log, scan_log, gate_log = _build(
        tmp_path, SEALED_MISS_SOURCE_CHANGED, CLEAN_SCAN
    )

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    seal_entries = [r for r in reasons if "comp-seal" in r]
    assert seal_entries == [
        "comp-seal: sealed provenance source_changed — run hotdocs generate comp-seal"
    ]
    assert not gate_log.exists(), "component-gate-runner must never be loaded"


def test_flagged_repository_scan_never_names_sealed_component(tmp_path):
    repo_root, prov_log, scan_log, gate_log = _build(tmp_path, SEALED_HIT, FLAGGED_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    reasons = list(field(report, "not_ready_reasons"))
    assert not any("comp-seal" in r for r in reasons), reasons
    components = field(report, "components")
    assert components["comp-seal"] == SEALED_HIT
    assert not gate_log.exists(), "component-gate-runner must never be loaded"