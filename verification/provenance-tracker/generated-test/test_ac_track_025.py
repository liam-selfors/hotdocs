# hotdocs-criterion: sha256:74d13e994c3ae25ad1161c1c7066e125689b1fbdf130acc1da307fd6b84104be
# AC-TRACK-025
"""AC-TRACK-025 (covers R-TRACK-009).

A non-sealed component's key from current_provenance_key is handed,
unchanged, to check_provenance as (component_id, spec_bundle_hash,
gate_versions, repo_root, spec_bundle_parts); a "dependency code differs"
miss makes the report not ready.
"""

import json
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n",
    )


def _provenance_checker_source(log_path):
    key_parts = {"spec": "sha256:s", "dependency_code": "sha256:d"}
    gate_versions = {"verifier": "v@1"}
    miss = {
        "hit": False,
        "reason": "dependency code differs",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }
    sealed_hit = {
        "hit": True,
        "sealed": True,
        "reason": None,
        "verification_report": {"overall": "pass"},
        "license_scan": None,
        "secret_scan": None,
        "owners": ["pipeline-team"],
        "source_hash": "sha256:k",
        "written_at": "2026-11-02T00:00:00Z",
    }
    return (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class _ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:h") + "\n"
        "        self.spec_bundle_parts = " + repr(key_parts) + "\n"
        "        self.gate_versions = " + repr(gate_versions) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = " + repr("sha256:e") + "\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return _ProvenanceKey()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    entry = {\n"
        "        'component_id': component_id,\n"
        "        'spec_bundle_hash': spec_bundle_hash,\n"
        "        'gate_versions': gate_versions,\n"
        "        'repo_root': str(repo_root),\n"
        "        'spec_bundle_parts': spec_bundle_parts,\n"
        "    }\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "    return " + repr(miss) + "\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return " + repr(sealed_hit) + "\n"
    )


def _secret_scanner_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )


def test_ac_track_025(tmp_path):
    repo_root = tmp_path / "repo"
    logs = tmp_path / "logs"
    logs.mkdir()
    check_log = logs / "check_provenance.log"
    scan_log = logs / "secret_scan.log"

    _build_corpus(repo_root)
    _write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        _provenance_checker_source(check_log),
    )
    _write(
        repo_root / "gen" / "secret-scanner" / "secret_scanner.py",
        _secret_scanner_source(scan_log),
    )

    report = provenance_tracker.check_readiness(repo_root)

    assert check_log.is_file(), "check_provenance was never called"
    lines = [ln for ln in check_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1, lines
    call = json.loads(lines[0])

    assert call["component_id"] == "comp-foo"
    assert call["spec_bundle_hash"] == "sha256:h"
    assert call["gate_versions"] == {"verifier": "v@1"}
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert call["spec_bundle_parts"] == {
        "spec": "sha256:s",
        "dependency_code": "sha256:d",
    }

    assert field(report, "ready") is False