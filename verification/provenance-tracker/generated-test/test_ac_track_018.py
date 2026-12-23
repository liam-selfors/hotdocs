# hotdocs-criterion: sha256:ce2f4d166a88fd8870bcac36a849c39807804c9077d8b67007e6ead216272793
import importlib.util
import sys
from pathlib import Path

import provenance_tracker


BAR_MESSAGE = (
    "corpus is not lint-clean: specs/components/bar/component.md:12: "
    "R-LINT-024: cites D1"
)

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

GATE_VERSIONS = {
    "compiler": "criterion-compiler@1.0.0",
    "generated_test": "generated_test@1.0.0",
    "verifier": "verifier-orchestrator@2.0.0",
    "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
    "secret_scanner": "secret_scanner@0.0.0",
    "generator": "generator@3.0.0+v11",
}

SPEC_BUNDLE_HASH = "sha256:" + "a" * 64
SPEC_BUNDLE_PARTS = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_component(repo_root, slug):
    text = (
        "---\n"
        + "id: comp-" + slug + "\n"
        + "title: " + slug.capitalize() + " component\n"
        + "status: draft\n"
        + "owners: [pipeline-team]\n"
        + "depends_on: []\n"
        + "sealed: true\n"
        + "source_path: legacy/" + slug + "/\n"
        + "---\n"
        + "\n"
        + "# " + slug.capitalize() + "\n"
        + "\n"
        + "A fixture component.\n"
    )
    write(repo_root / "specs" / "components" / slug / "component.md", text)


def write_provenance_checker(repo_root, log_path):
    lines = [
        "import copy",
        "",
        "LOG = " + repr(str(log_path)),
        "BAR_MESSAGE = " + repr(BAR_MESSAGE),
        "HIT = " + repr(PASSING_HIT),
        "GATE_VERSIONS = " + repr(GATE_VERSIONS),
        "SPEC_BUNDLE_HASH = " + repr(SPEC_BUNDLE_HASH),
        "SPEC_BUNDLE_PARTS = " + repr(SPEC_BUNDLE_PARTS),
        "",
        "",
        "def _log(name, component_id):",
        "    with open(LOG, 'a', encoding='utf-8') as f:",
        "        f.write(name + ' ' + str(component_id) + '\\n')",
        "",
        "",
        "class _Key:",
        "    def __init__(self):",
        "        self.spec_bundle_hash = SPEC_BUNDLE_HASH",
        "        self.spec_bundle_parts = dict(SPEC_BUNDLE_PARTS)",
        "        self.gate_versions = dict(GATE_VERSIONS)",
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,",
        "                        'adapter_sha256': 'sha256:' + 'd' * 64,",
        "                        'versions': {'python': '3.14.6'}, 'lockfile_sha256': None}]",
        "        self.drivers = []",
        "",
        "",
        "def current_sealed_key(component_id, repo_root):",
        "    _log('current_sealed_key', component_id)",
        "    return None",
        "",
        "",
        "def current_provenance_key(component_id, repo_root):",
        "    _log('current_provenance_key', component_id)",
        "    if component_id == 'comp-bar':",
        "        raise Exception(BAR_MESSAGE)",
        "    return _Key()",
        "",
        "",
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):",
        "    _log('check_provenance', component_id)",
        "    return copy.deepcopy(HIT)",
        "",
        "",
        "def check_sealed_provenance(component_id, repo_root):",
        "    _log('check_sealed_provenance', component_id)",
        "    return {'hit': False, 'sealed': False, 'reason': 'not_sealed',",
        "            'verification_report': None, 'license_scan': None, 'secret_scan': None,",
        "            'owners': None, 'source_hash': None, 'written_at': None}",
        "",
    ]
    write(
        repo_root / "gen" / "provenance-checker" / "provenance_checker.py",
        "\n".join(lines),
    )


def write_secret_scanner(repo_root, log_path):
    lines = [
        "LOG = " + repr(str(log_path)),
        "",
        "",
        "def scan(repo_root):",
        "    with open(LOG, 'a', encoding='utf-8') as f:",
        "        f.write(str(repo_root) + '\\n')",
        "    return {'flagged': False, 'matches': []}",
        "",
        "",
        "def gate_version(repo_root):",
        "    return 'secret_scanner@0.0.0'",
        "",
    ]
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", "\n".join(lines))


def test_ac_track_018_unbuildable_bundle_is_not_ready_without_raising(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    checker_log = tmp_path / "checker.log"
    scan_log = tmp_path / "scan.log"

    write_component(repo_root, "foo")
    write_component(repo_root, "bar")
    write_provenance_checker(repo_root, checker_log)
    write_secret_scanner(repo_root, scan_log)

    report = provenance_tracker.check_readiness(repo_root)

    components = field(report, "components")
    assert components["comp-foo"] == PASSING_HIT
    assert components["comp-bar"] == {
        "hit": False,
        "reason": "spec bundle unavailable: " + BAR_MESSAGE,
    }

    assert field(report, "ready") is False

    reasons = list(field(report, "not_ready_reasons"))
    assert "comp-bar: spec bundle unavailable: " + BAR_MESSAGE in reasons
    assert not any("comp-foo" in r for r in reasons), reasons

    # The faked provenance-checker was really the one used.
    log_lines = checker_log.read_text(encoding="utf-8").splitlines()
    assert "current_provenance_key comp-bar" in log_lines
    assert "check_provenance comp-foo" in log_lines