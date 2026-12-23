# hotdocs-criterion: sha256:fa7cdefe174b93cf7f59a64a062b42587000409f3fc180a040260c0662d78899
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
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "class _ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:h") + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + "\n"
        "        self.gate_versions = " + repr({"verifier": "v@1"}) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_sealed_key', 'component_id': component_id})\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log({'fn': 'current_provenance_key', 'component_id': component_id})\n"
        "    return _ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log({'fn': 'check_provenance', 'args': [component_id, spec_bundle_hash, gate_versions, str(repo_root), spec_bundle_parts]})\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': " + repr("dependency code differs") + ",\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log({'fn': 'check_sealed_provenance', 'component_id': component_id})\n"
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def _write_secret_scanner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def test_ac_track_025_dependency_parts_passed_and_not_ready(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    prov_log = logs / "provenance_checker.log"
    scan_log = logs / "secret_scanner.log"

    _build_corpus(repo_root)
    _write_provenance_checker(repo_root, prov_log)
    _write_secret_scanner(repo_root, scan_log)

    report = provenance_tracker.check_readiness(repo_root)

    entries = []
    if prov_log.exists():
        for line in prov_log.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entries.append(json.loads(line))

    calls = [e for e in entries if e["fn"] == "check_provenance"]
    assert len(calls) == 1, entries
    component_id, bundle_hash, gate_versions, logged_root, parts = calls[0]["args"]
    assert component_id == "comp-foo"
    assert bundle_hash == "sha256:h"
    assert gate_versions == {"verifier": "v@1"}
    assert Path(logged_root).resolve() == repo_root.resolve()
    assert parts == {"spec": "sha256:s", "dependency_code": "sha256:d"}

    assert not any(e["fn"] == "check_sealed_provenance" for e in entries)

    assert field(report, "ready") is False