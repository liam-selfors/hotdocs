# hotdocs-criterion: sha256:dc9ca5a7e3fcaaa8a88d4a6201584962a32c9a9584ae2bfbefc71a94153e48f4
import copy
from pathlib import Path

import provenance_tracker


BAR_MESSAGE = (
    "corpus is not lint-clean: specs/components/bar/component.md:12: "
    "R-LINT-024: cites D1"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _v(component_id):
    return {
        "component_id": component_id,
        "criteria": [],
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
        "overall": "pass",
    }


def _l(component_id):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _s():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _v(component_id),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _write_component(repo_root, slug):
    d = repo_root / "specs" / "components" / slug
    d.mkdir(parents=True, exist_ok=True)
    text = (
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + " component\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# " + slug + "\n"
    )
    (d / "component.md").write_text(text, encoding="utf-8")


def _write_provenance_checker(repo_root, log_path):
    d = repo_root / "gen" / "provenance-checker"
    d.mkdir(parents=True, exist_ok=True)
    lines = [
        "import copy",
        "",
        "LOG = " + repr(str(log_path)),
        "BAR_MESSAGE = " + repr(BAR_MESSAGE),
        "HIT = " + repr(_hit("comp-foo")),
        "",
        "",
        "def _log(name, component_id):",
        "    with open(LOG, 'a', encoding='utf-8') as f:",
        "        f.write(name + ' ' + str(component_id) + '\\n')",
        "",
        "",
        "class _Key:",
        "    def __init__(self):",
        "        self.spec_bundle_hash = 'sha256:h'",
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}",
        "        self.gate_versions = {'verifier': 'v@1'}",
        "        self.assets = []",
        "        self.drivers = []",
        "        self.indirect_code = {}",
        "        self.testing_hash = 'sha256:e'",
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
        "    return {",
        "        'hit': False,",
        "        'sealed': False,",
        "        'reason': 'not_sealed',",
        "        'verification_report': None,",
        "        'license_scan': None,",
        "        'secret_scan': None,",
        "        'owners': None,",
        "        'source_hash': None,",
        "        'written_at': None,",
        "    }",
        "",
    ]
    (d / "provenance_checker.py").write_text("\n".join(lines), encoding="utf-8")


def _write_secret_scanner(repo_root, log_path):
    d = repo_root / "gen" / "secret-scanner"
    d.mkdir(parents=True, exist_ok=True)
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
        "    return 'ss@1'",
        "",
    ]
    (d / "secret_scanner.py").write_text("\n".join(lines), encoding="utf-8")


def test_ac_track_018_spec_bundle_unavailable_for_one_component(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    checker_log = logs / "provenance_checker.log"
    scan_log = logs / "secret_scan.log"

    _write_component(repo_root, "foo")
    _write_component(repo_root, "bar")
    _write_provenance_checker(repo_root, checker_log)
    _write_secret_scanner(repo_root, scan_log)

    # Must return without raising.
    report = provenance_tracker.check_readiness(repo_root)

    components = field(report, "components")

    # comp-foo is the hit, verbatim.
    expected_foo = _hit("comp-foo")
    foo_entry = components["comp-foo"]
    if isinstance(foo_entry, dict):
        assert foo_entry == expected_foo
    else:
        for name, value in expected_foo.items():
            assert field(foo_entry, name) == value

    # comp-bar's entry is the spec-bundle-unavailable miss.
    expected_bar = {
        "hit": False,
        "reason": "spec bundle unavailable: " + BAR_MESSAGE,
    }
    bar_entry = components["comp-bar"]
    if isinstance(bar_entry, dict):
        assert bar_entry == expected_bar
    else:
        assert field(bar_entry, "hit") is False
        assert field(bar_entry, "reason") == expected_bar["reason"]

    assert field(report, "ready") is False

    reasons = list(field(report, "not_ready_reasons"))
    assert "comp-bar: spec bundle unavailable: " + BAR_MESSAGE in reasons
    for entry in reasons:
        assert "comp-foo" not in entry, entry

    # The faked checker was the one consulted, and comp-foo was checked.
    calls = checker_log.read_text(encoding="utf-8").splitlines()
    assert "check_provenance comp-foo" in calls
    assert "current_provenance_key comp-bar" in calls