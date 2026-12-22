# hotdocs-criterion: sha256:e754db183193d4bfaab654714195c2c540735da289e0607415c733d69f6e8ca2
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
    "source_hash": "sha256:" + "0" * 64,
    "written_at": "2026-11-02T00:00:00Z",
}

SEALED_MISS = {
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

PASSING_HIT = {
    "hit": True,
    "reason": None,
    "verification_report": {"overall": "pass", "requirement_results": {}},
    "license_scan": {"blocked": False},
    "secret_scan": None,
    "environment_changes": [],
}

CLEAN_SCAN = {"flagged": False, "matches": []}
FLAGGED_SCAN = {
    "flagged": True,
    "matches": [
        {"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}
    ],
}

SPEC_BUNDLE_HASH = "sha256:" + "a" * 64
GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component(repo_root, slug, sealed):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: Fixture " + slug,
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
    ]
    if sealed:
        lines.append("sealed: true")
        lines.append("source_path: legacy/" + slug + "/")
    lines.append("---")
    lines.append("")
    lines.append("# Fixture " + slug)
    lines.append("")
    _write(repo_root / "specs" / "components" / slug / "component.md", "\n".join(lines) + "\n")


def _build(tmp_path, sealed_result, scan_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    checker_log = logs / "checker.log"
    scan_log = logs / "scan.log"
    gate_log = logs / "gate_runner.log"

    _component(repo_root, "seal", True)
    _component(repo_root, "plain", False)

    checker_src = (
        "import json\n"
        "LOG = " + repr(str(checker_log)) + "\n"
        "SEALED_RESULT = " + repr(sealed_result) + "\n"
        "PASSING_HIT = " + repr(PASSING_HIT) + "\n"
        "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH) + "\n"
        "GATE_VERSIONS = " + repr(GATE_VERSIONS) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "class _Obj:\n"
        "    def __init__(self, **kw):\n"
        "        self.__dict__.update(kw)\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log(['current_sealed_key', component_id, str(repo_root)])\n"
        "    if component_id == 'comp-seal':\n"
        "        return _Obj(owners=['pipeline-team'], source_path='legacy/seal/',\n"
        "                    source_hash='sha256:' + '0' * 64,\n"
        "                    verifier_version='verifier-orchestrator@2.0.0')\n"
        "    return None\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log(['check_sealed_provenance', component_id, str(repo_root)])\n"
        "    return dict(SEALED_RESULT)\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log(['current_provenance_key', component_id, str(repo_root)])\n"
        "    return _Obj(spec_bundle_hash=SPEC_BUNDLE_HASH,\n"
        "                spec_bundle_parts={'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
        "                gate_versions=dict(GATE_VERSIONS),\n"
        "                assets=[], drivers=[])\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log(['check_provenance', component_id, spec_bundle_hash, gate_versions, str(repo_root)])\n"
        "    return dict(PASSING_HIT)\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)

    scanner_src = (
        "LOG = " + repr(str(scan_log)) + "\n"
        "RESULT = " + repr(scan_result) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return dict(RESULT)\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return dict(RESULT)\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", scanner_src)

    gate_src = (
        "with open(" + repr(str(gate_log)) + ", 'a', encoding='utf-8') as _fh:\n"
        "    _fh.write('loaded\\n')\n"
    )
    _write(repo_root / "gen" / "component-gate-runner" / "component_gate_runner.py", gate_src)

    return repo_root, checker_log, scan_log, gate_log


def _calls(checker_log):
    if not checker_log.exists():
        return []
    return [json.loads(line) for line in checker_log.read_text(encoding="utf-8").splitlines() if line.strip()]


def _ids_for(calls, name):
    return sorted(c[1] for c in calls if c[0] == name)


def test_sealed_component_routed_to_sealed_check(tmp_path):
    repo_root, checker_log, scan_log, gate_log = _build(tmp_path, SEALED_HIT, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    calls = _calls(checker_log)
    assert _ids_for(calls, "check_sealed_provenance") == ["comp-seal"]
    assert _ids_for(calls, "check_provenance") == ["comp-plain"]
    assert _ids_for(calls, "current_provenance_key") == ["comp-plain"]
    for c in calls:
        if c[0] == "check_provenance":
            assert c[2] == SPEC_BUNDLE_HASH
            assert c[3] == GATE_VERSIONS

    components = field(report, "components")
    assert components["comp-seal"] == SEALED_HIT

    assert not gate_log.exists()


def test_sealed_miss_reason_reported(tmp_path):
    repo_root, checker_log, scan_log, gate_log = _build(tmp_path, SEALED_MISS, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    seal_entries = [r for r in reasons if "comp-seal" in r]
    assert seal_entries == [
        "comp-seal: sealed provenance source_changed \u2014 run hotdocs generate comp-seal"
    ]
    assert not gate_log.exists()


def test_sealed_readiness_ignores_secret_scan(tmp_path):
    repo_root, checker_log, scan_log, gate_log = _build(tmp_path, SEALED_HIT, FLAGGED_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert scan_log.exists()
    reasons = list(field(report, "not_ready_reasons"))
    assert [r for r in reasons if "comp-seal" in r] == []
    assert field(report, "components")["comp-seal"] == SEALED_HIT
    assert not gate_log.exists()