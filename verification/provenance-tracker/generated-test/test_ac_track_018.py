# hotdocs-criterion: sha256:44183478c25b90ba05c20fcdeb74a7052afe067766e24e60db3016dab8cfe1d4
import json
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
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "0" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "pass",
    },
    "license_scan": {
        "component_id": "comp-foo",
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
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_component(repo_root, slug):
    write(
        repo_root / "specs" / "components" / slug / "component.md",
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: " + slug.capitalize() + " component\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "---\n\n"
        + "# " + slug.capitalize() + "\n\n"
        + "A fixture component.\n",
    )


def write_fake_provenance_checker(repo_root, log_path):
    src = (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "BAR_MESSAGE = " + repr(BAR_MESSAGE) + "\n"
        "FOO_HIT = " + repr(FOO_HIT) + "\n"
        "GATE_VERSIONS = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@2.0.0",
            "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self, spec_bundle_hash, spec_bundle_parts, gate_versions, assets, drivers):\n"
        "        self.spec_bundle_hash = spec_bundle_hash\n"
        "        self.spec_bundle_parts = spec_bundle_parts\n"
        "        self.gate_versions = gate_versions\n"
        "        self.assets = assets\n"
        "        self.drivers = drivers\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id)\n"
        "    if component_id == 'comp-bar':\n"
        "        raise Exception(BAR_MESSAGE)\n"
        "    return ProvenanceKey(\n"
        "        'sha256:' + 'a' * 64,\n"
        "        {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64},\n"
        "        dict(GATE_VERSIONS),\n"
        "        [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "          'adapter_sha256': 'sha256:' + 'd' * 64,\n"
        "          'versions': {'python': '3.12.4'}, 'lockfile_sha256': None}],\n"
        "        [],\n"
        "    )\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id)\n"
        "    if component_id == 'comp-foo':\n"
        "        return FOO_HIT\n"
        "    return {'hit': False, 'reason': 'no manifest', 'verification_report': None,\n"
        "            'license_scan': None, 'secret_scan': None, 'environment_changes': []}\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + component_id)\n"
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "            'owners': None, 'source_hash': None, 'written_at': None}\n"
    )
    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def write_fake_secret_scanner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def test_ac_track_018_unbuildable_bundle_is_a_reason_not_an_exception(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    checker_log = tmp_path / "checker.log"
    scan_log = tmp_path / "scan.log"

    write_component(repo_root, "foo")
    write_component(repo_root, "bar")
    write_fake_provenance_checker(repo_root, checker_log)
    write_fake_secret_scanner(repo_root, scan_log)

    report = provenance_tracker.check_readiness(repo_root)

    components = field(report, "components")
    foo_entry = components["comp-foo"]
    assert json.loads(json.dumps(foo_entry)) == FOO_HIT

    bar_entry = components["comp-bar"]
    assert dict(bar_entry) == {
        "hit": False,
        "reason": "spec bundle unavailable: " + BAR_MESSAGE,
    }

    assert field(report, "ready") is False

    reasons = list(field(report, "not_ready_reasons"))
    assert "comp-bar: spec bundle unavailable: " + BAR_MESSAGE in reasons
    assert not any("comp-foo" in r for r in reasons), reasons

    # The fake checker was actually consulted for both components.
    log_lines = checker_log.read_text(encoding="utf-8").splitlines()
    assert "current_provenance_key comp-bar" in log_lines
    assert "check_provenance comp-foo" in log_lines