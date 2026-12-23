# hotdocs-criterion: sha256:7b9d8813fcb260b94e1b118e4d475ca3338f7955f87789bb1c3435eb0011b948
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
    "environment_error": None,
    "code_changes": [],
}

CLEAN_SCAN = {"flagged": False, "matches": []}

FLAGGED_SCAN = {
    "flagged": True,
    "matches": [
        {"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}
    ],
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _component_md(component_id, slug, sealed):
    text = (
        "---\n"
        + "id: " + component_id + "\n"
        + "title: " + slug + " component\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
    )
    if sealed:
        text += "sealed: true\n" + "source_path: legacy/" + slug + "/\n"
    text += "---\n\n# " + slug + "\n\nA fixture component.\n"
    return text


def _provenance_checker_source(log_path, sealed_result, provenance_result):
    return (
        "import json\n"
        + "LOG = " + repr(str(log_path)) + "\n"
        + "SEALED_RESULT = " + repr(sealed_result) + "\n"
        + "PROVENANCE_RESULT = " + repr(provenance_result) + "\n"
        + "\n"
        + "def _log(name, *args):\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write(json.dumps([name] + [str(a) for a in args]) + '\\n')\n"
        + "\n"
        + "class _SealedKey:\n"
        + "    def __init__(self):\n"
        + "        self.owners = ['pipeline-team']\n"
        + "        self.source_path = 'legacy/seal/'\n"
        + "        self.source_hash = 'sha256:' + '0' * 64\n"
        + "        self.verifier_version = 'verifier-orchestrator@2.0.0'\n"
        + "\n"
        + "class _ProvenanceKey:\n"
        + "    def __init__(self):\n"
        + "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        + "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        + "        self.gate_versions = {\n"
        + "            'compiler': 'criterion-compiler@1.0.0',\n"
        + "            'generated_test': 'generated_test@1.0.0',\n"
        + "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        + "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        + "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        + "            'generator': 'generator@3.0.0+v11',\n"
        + "        }\n"
        + "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        + "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        + "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        + "        self.drivers = []\n"
        + "\n"
        + "def current_sealed_key(component_id, repo_root):\n"
        + "    _log('current_sealed_key', component_id, repo_root)\n"
        + "    if component_id == 'comp-seal':\n"
        + "        return _SealedKey()\n"
        + "    return None\n"
        + "\n"
        + "def check_sealed_provenance(component_id, repo_root):\n"
        + "    _log('check_sealed_provenance', component_id, repo_root)\n"
        + "    return dict(SEALED_RESULT)\n"
        + "\n"
        + "def current_provenance_key(component_id, repo_root):\n"
        + "    _log('current_provenance_key', component_id, repo_root)\n"
        + "    return _ProvenanceKey()\n"
        + "\n"
        + "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        + "    _log('check_provenance', component_id, spec_bundle_hash, repo_root)\n"
        + "    return dict(PROVENANCE_RESULT)\n"
    )


def _secret_scanner_source(log_path, result):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + "RESULT = " + repr(result) + "\n"
        + "\n"
        + "def scan(repo_root):\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write(str(repo_root) + '\\n')\n"
        + "    return dict(RESULT)\n"
        + "\n"
        + "def scan_files(paths, repo_root=None):\n"
        + "    return dict(RESULT)\n"
        + "\n"
        + "def gate_version(repo_root):\n"
        + "    return 'secret_scanner@0.0.0'\n"
        + "\n"
        + "def propose(repo_root):\n"
        + "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )


def _gate_runner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        + "with open(LOG, 'a') as f:\n"
        + "    f.write('loaded\\n')\n"
        + "\n"
        + "def run_gates(*args, **kwargs):\n"
        + "    with open(LOG, 'a') as f:\n"
        + "        f.write('called\\n')\n"
        + "    raise RuntimeError('component-gate-runner must not be called')\n"
    )


def _build(tmp_path, sealed_result, scan_result):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    checker_log = logs / "provenance_checker.log"
    scan_log = logs / "secret_scanner.log"
    gate_log = logs / "component_gate_runner.log"

    _write(
        repo_root / "specs" / "components" / "seal" / "component.md",
        _component_md("comp-seal", "seal", True),
    )
    _write(
        repo_root / "specs" / "components" / "plain" / "component.md",
        _component_md("comp-plain", "plain", False),
    )
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_source(checker_log, sealed_result, PASSING_HIT),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(scan_log, scan_result),
    )
    _write(
        repo_root / "gen" / "component-gate-runner" / "component_gate_runner.py",
        _gate_runner_source(gate_log),
    )
    return repo_root, checker_log, scan_log, gate_log


def _calls(log_path):
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text().splitlines() if line.strip()]


def _ids_for(calls, name):
    return [c[1] for c in calls if c[0] == name]


def _as_dict(value):
    if isinstance(value, dict):
        return dict(value)
    if hasattr(value, "to_dict") and callable(value.to_dict):
        return dict(value.to_dict())
    return value


def test_sealed_component_checked_by_sealed_path_only(tmp_path):
    repo_root, checker_log, scan_log, gate_log = _build(tmp_path, SEALED_HIT, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    calls = _calls(checker_log)
    assert _ids_for(calls, "check_sealed_provenance") == ["comp-seal"]
    assert _ids_for(calls, "check_provenance") == ["comp-plain"]
    assert _ids_for(calls, "current_provenance_key") == ["comp-plain"]

    components = field(report, "components")
    assert _as_dict(components["comp-seal"]) == SEALED_HIT

    assert not gate_log.exists() or gate_log.read_text() == ""


def test_sealed_miss_reported_with_exact_reason(tmp_path):
    repo_root, checker_log, scan_log, gate_log = _build(tmp_path, SEALED_MISS, CLEAN_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    reasons = list(field(report, "not_ready_reasons"))
    seal_entries = [r for r in reasons if "comp-seal" in r]
    assert seal_entries == [
        "comp-seal: sealed provenance source_changed — run hotdocs generate comp-seal"
    ]
    assert not gate_log.exists() or gate_log.read_text() == ""


def test_sealed_readiness_ignores_secret_scan(tmp_path):
    repo_root, checker_log, scan_log, gate_log = _build(tmp_path, SEALED_HIT, FLAGGED_SCAN)

    report = provenance_tracker.check_readiness(repo_root)

    reasons = list(field(report, "not_ready_reasons"))
    assert not any("comp-seal" in r for r in reasons), reasons
    components = field(report, "components")
    assert _as_dict(components["comp-seal"]) == SEALED_HIT