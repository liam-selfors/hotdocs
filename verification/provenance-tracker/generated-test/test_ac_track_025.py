# hotdocs-criterion: sha256:1c060047b6a16ab6827c2d1c7fd99c3f5d5eec845ce0c7020c98585e8c604169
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
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n",
    )


def _write_provenance_checker(repo_root, log_path):
    src = (
        "import json\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:h") + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + "\n"
        "        self.gate_versions = " + repr({"verifier": "v@1"}) + "\n"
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
        "    return _Key()\n"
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
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(json.dumps(entry) + '\\n')\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': " + repr("dependency code differs") + ",\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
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
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def _write_secret_scanner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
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
        "def scan_files(paths, repo_root=None):\n"
        "    return scan(repo_root)\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def test_ac_track_025_key_values_passed_unchanged_to_check_provenance(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    check_log = logs / "check_provenance.log"
    scan_log = logs / "secret_scan.log"

    _build_corpus(repo_root)
    _write_provenance_checker(repo_root, check_log)
    _write_secret_scanner(repo_root, scan_log)

    report = provenance_tracker.check_readiness(repo_root)

    assert check_log.is_file(), "check_provenance was never called"
    lines = [ln for ln in check_log.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1, lines
    call = json.loads(lines[0])
    assert call["component_id"] == "comp-foo"
    assert call["spec_bundle_hash"] == "sha256:h"
    assert call["gate_versions"] == {"verifier": "v@1"}
    assert Path(call["repo_root"]).resolve() == repo_root.resolve()
    assert call["spec_bundle_parts"] == {"spec": "sha256:s", "dependency_code": "sha256:d"}

    assert field(report, "ready") is False