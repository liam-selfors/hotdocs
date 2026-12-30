# hotdocs-criterion: sha256:980ac5cc3c48365c8db0ec56122e5086318690e70e6b8678ad9659237d77da66
"""AC-TRACK-016: check_readiness judges secrets by one fresh repository scan.

Covers R-TRACK-016.
"""

import copy
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-plain"
SLUG = "plain"

KEY_FIELDS = {
    "spec_bundle_hash": "sha256:h",
    "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
    "gate_versions": {"verifier": "v@1"},
    "assets": [],
    "drivers": [],
    "indirect_code": {},
    "testing_hash": "sha256:e",
}

V = {
    "component_id": COMPONENT_ID,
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

L = {
    "component_id": COMPONENT_ID,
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


def make_s(flagged, matches):
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": flagged,
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


STORED_SECRET_SCAN = make_s(True, [])
CLEAN_SCAN = make_s(False, [])
FLAGGED_SCAN = make_s(
    True,
    [{"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}],
)

HIT = {
    "hit": True,
    "reason": None,
    "verification_report": V,
    "license_scan": L,
    "secret_scan": STORED_SECRET_SCAN,
    "environment_changes": [],
    "environment_error": None,
    "code_changes": [],
    "notes": [],
}

SEALED_MISS = {
    "hit": False,
    "sealed": False,
    "reason": "not_sealed",
    "verification_report": None,
    "license_scan": None,
    "secret_scan": None,
    "owners": None,
    "source_hash": None,
    "written_at": None,
}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    write(
        repo_root / "specs" / "components" / SLUG / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Plain\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Plain\n",
    )


def write_provenance_checker(repo_root):
    src = (
        "class _Key(object):\n"
        "    pass\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    k = _Key()\n"
        "    for name, value in " + repr(KEY_FIELDS) + ".items():\n"
        "        setattr(k, name, value)\n"
        "    return k\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return " + repr(HIT) + "\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return " + repr(SEALED_MISS) + "\n"
    )
    write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def write_secret_scanner(repo_root, log_path, mode):
    if mode == "raise":
        body = "    raise RuntimeError('boom')\n"
    elif mode == "flagged":
        body = "    return " + repr(FLAGGED_SCAN) + "\n"
    else:
        body = "    return " + repr(CLEAN_SCAN) + "\n"
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        + body
        + "\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return " + repr(make_s(False, [])) + "\n"
        "\n"
        "\n"
        "def propose(repo_root):\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def write_impact_analyzer(repo_root):
    src = (
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    return {'impacted': [], 'precondition_error': 'corpus is not lint-clean'}\n"
    )
    write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", src)


def setup(tmp_path, mode):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log_path = log_dir / "secret_scan.log"
    build_corpus(repo_root)
    write_provenance_checker(repo_root)
    write_secret_scanner(repo_root, log_path, mode)
    return repo_root, log_path


def read_log(log_path):
    if not log_path.exists():
        return []
    return log_path.read_text(encoding="utf-8").splitlines()


def as_plain(value):
    if value is None or isinstance(value, dict):
        return value
    if callable(getattr(value, "to_dict", None)):
        return value.to_dict()
    return value


def test_clean_fresh_scan_is_reported_and_stored_scan_is_ignored(tmp_path):
    repo_root, log_path = setup(tmp_path, "clean")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []
    assert read_log(log_path) == [str(repo_root)]
    assert as_plain(field(report, "secret_scan")) == CLEAN_SCAN
    assert as_plain(field(report, "secret_scan"))["flagged"] is False
    assert as_plain(field(report, "secret_scan"))["matches"] == []

    components = field(report, "components")
    entry = components[COMPONENT_ID]
    assert as_plain(field(entry, "secret_scan")) == copy.deepcopy(STORED_SECRET_SCAN)


def test_flagged_fresh_scan_makes_report_not_ready(tmp_path):
    repo_root, log_path = setup(tmp_path, "flagged")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan flagged: a/b.py:3 AWS Access Key"
    ]
    assert read_log(log_path) == [str(repo_root)]


def test_failed_scan_is_reported_unavailable_without_raising(tmp_path):
    repo_root, log_path = setup(tmp_path, "raise")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "secret_scan") is None
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan unavailable: RuntimeError: boom"
    ]


def test_precondition_error_never_calls_scan(tmp_path):
    repo_root, log_path = setup(tmp_path, "clean")
    write_impact_analyzer(repo_root)

    report = provenance_tracker.check_readiness(repo_root, [COMPONENT_ID])

    assert read_log(log_path) == []
    assert field(report, "secret_scan") is None