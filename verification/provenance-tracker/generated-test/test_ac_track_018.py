# hotdocs-criterion: sha256:665fd2456b114a3fd7c6119ef13b12e403c4f6b9b19420bcf2b359e12e723270
"""AC-TRACK-018: a component whose spec bundle cannot be built is not ready,
and every other component is still checked as usual."""

from pathlib import Path

import provenance_tracker


BAR_MESSAGE = (
    "corpus is not lint-clean: specs/components/bar/component.md:12: "
    "R-LINT-024: cites D1"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def as_plain(value):
    if isinstance(value, dict):
        return dict(value)
    to_dict = getattr(value, "to_dict", None)
    if callable(to_dict):
        return to_dict()
    return {k: v for k, v in vars(value).items() if not k.startswith("_")}


def verification_report(component_id):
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


def license_scan(component_id):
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


def secret_scan():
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


def passing_hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": verification_report(component_id),
        "license_scan": license_scan(component_id),
        "secret_scan": secret_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def write_component(repo_root, slug):
    d = repo_root / "specs" / "components" / slug
    d.mkdir(parents=True, exist_ok=True)
    (d / "component.md").write_text(
        "---\n"
        "id: comp-" + slug + "\n"
        "title: " + slug.capitalize() + " component\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "---\n"
        "\n"
        "# " + slug + "\n",
        encoding="utf-8",
    )


def write_provenance_checker(repo_root, log_path, foo_hit):
    d = repo_root / "gen" / "provenance-checker"
    d.mkdir(parents=True, exist_ok=True)
    source = (
        "LOG = " + repr(str(log_path)) + "\n"
        "BAR_MESSAGE = " + repr(BAR_MESSAGE) + "\n"
        "FOO_HIT = " + repr(foo_hit) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "class ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + component_id)\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + component_id)\n"
        "    if component_id == 'comp-bar':\n"
        "        raise Exception(BAR_MESSAGE)\n"
        "    return ProvenanceKey()\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + component_id)\n"
        "    if component_id == 'comp-foo':\n"
        "        import copy\n"
        "        return copy.deepcopy(FOO_HIT)\n"
        "    return {\n"
        "        'hit': False,\n"
        "        'reason': 'no manifest',\n"
        "        'verification_report': None,\n"
        "        'license_scan': None,\n"
        "        'secret_scan': None,\n"
        "        'environment_changes': [],\n"
        "        'environment_error': None,\n"
        "        'code_changes': [],\n"
        "        'notes': [],\n"
        "    }\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + component_id)\n"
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
    (d / "provenance_checker.py").write_text(source, encoding="utf-8")


def write_secret_scanner(repo_root, log_path):
    d = repo_root / "gen" / "secret-scanner"
    d.mkdir(parents=True, exist_ok=True)
    source = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    (d / "secret_scanner.py").write_text(source, encoding="utf-8")


def test_ac_track_018_unbuildable_bundle_is_not_ready_others_checked(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    checker_log = logs / "provenance_checker.log"
    scan_log = logs / "secret_scanner.log"

    write_component(repo_root, "foo")
    write_component(repo_root, "bar")

    foo_hit = passing_hit("comp-foo")
    write_provenance_checker(repo_root, checker_log, foo_hit)
    write_secret_scanner(repo_root, scan_log)

    # Must return without raising.
    report = provenance_tracker.check_readiness(repo_root)

    components = field(report, "components")
    assert "comp-foo" in components
    assert "comp-bar" in components

    assert as_plain(components["comp-foo"]) == passing_hit("comp-foo")

    assert as_plain(components["comp-bar"]) == {
        "hit": False,
        "reason": "spec bundle unavailable: " + BAR_MESSAGE,
    }

    assert field(report, "ready") is False

    reasons = list(field(report, "not_ready_reasons"))
    assert "comp-bar: spec bundle unavailable: " + BAR_MESSAGE in reasons
    assert not any("comp-foo" in r for r in reasons), reasons