# hotdocs-criterion: sha256:5a152e1ffd47002b20e10304e49ae4dca52062880bc6783532d424e17363bb1b
from pathlib import Path

import provenance_tracker


BAR_MESSAGE = (
    "corpus is not lint-clean: specs/components/bar/component.md:12: "
    "R-LINT-024: cites D1"
)

FOO_HIT = {
    "hit": True,
    "reason": None,
    "verification_report": {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    },
    "license_scan": {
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
    },
    "secret_scan": {
        "scope": "full",
        "gate_version": "secret_scanner@0.0.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    },
    "environment_changes": [],
}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_component(repo_root, slug):
    base = repo_root / "specs" / "components" / slug
    _write(
        base / "component.md",
        "---\n"
        "id: comp-" + slug + "\n"
        "title: Component " + slug + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# Component " + slug + "\n",
    )
    up = slug.upper()
    _write(
        base / "requirements" / ("R-" + up + "-001.md"),
        "# R-" + up + "-001\n\n**R-" + up + "-001** — MUST do a thing.\n",
    )
    _write(
        base / "acceptance" / ("AC-" + up + "-001.md"),
        "# AC-" + up + "-001\n\nCovers: R-" + up + "-001\nKind: generated-test\n",
    )


def _write_fakes(repo_root, log_path):
    checker_src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "BAR_MESSAGE = " + repr(BAR_MESSAGE) + "\n"
        "FOO_HIT = " + repr(FOO_HIT) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self, component_id):\n"
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "                        'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id)\n"
        "    if component_id == 'comp-bar':\n"
        "        raise Exception(BAR_MESSAGE)\n"
        "    return _Key(component_id)\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id)\n"
        "    if component_id == 'comp-foo':\n"
        "        return dict(FOO_HIT)\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)

    scanner_src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('scan ' + str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", scanner_src)


def test_ac_track_018_unbuildable_bundle_is_not_ready_others_checked(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_component(repo_root, "foo")
    _write_component(repo_root, "bar")
    _write_fakes(repo_root, log_path)

    report = provenance_tracker.check_readiness(repo_root)

    components = field(report, "components")
    assert components["comp-foo"] == FOO_HIT
    assert components["comp-bar"] == {
        "hit": False,
        "reason": "spec bundle unavailable: " + BAR_MESSAGE,
    }
    assert field(report, "ready") is False

    reasons = list(field(report, "not_ready_reasons"))
    assert "comp-bar: spec bundle unavailable: " + BAR_MESSAGE in reasons
    assert not any("comp-foo" in r for r in reasons)

    log_lines = log_path.read_text(encoding="utf-8").splitlines()
    assert "check_provenance comp-foo" in log_lines
    assert "check_provenance comp-bar" not in log_lines