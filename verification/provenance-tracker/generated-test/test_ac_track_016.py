# hotdocs-criterion: sha256:bdcd24b284a4c1bcea238eafa90fb7f3c55fc0396ebf6ea6a8e392427ef45d06
"""AC-TRACK-016: check_readiness judges secrets by one fresh repository scan."""

import copy
from pathlib import Path

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


V = {
    "component_id": "comp-plain",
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
    "component_id": "comp-plain",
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

STORED_SECRET_SCAN = {
    "scope": "full",
    "gate_version": "ss@1",
    "flagged": True,
    "matches": [],
    "allowed": [],
    "digests": [],
    "unused_allowlist_entries": [],
    "notified": False,
    "notification_delivery_error": None,
    "cache_hit": False,
}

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

CLEAN = {"flagged": False, "matches": []}
FLAGGED = {
    "flagged": True,
    "matches": [
        {"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}
    ],
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    _write(
        repo_root / "specs" / "components" / "plain" / "component.md",
        "---\n"
        "id: comp-plain\n"
        "title: Plain\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Plain\n",
    )
    source = (
        "import copy\n"
        "\n"
        "HIT = " + repr(HIT) + "\n"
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
        "    return copy.deepcopy(HIT)\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", source)


def _write_secret_scanner(repo_root, log_path, mode):
    source = (
        "import copy\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "MODE = " + repr(mode) + "\n"
        "CLEAN = " + repr(CLEAN) + "\n"
        "FLAGGED = " + repr(FLAGGED) + "\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr("ss@1") + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    if MODE == 'raise':\n"
        "        raise RuntimeError('boom')\n"
        "    if MODE == 'flagged':\n"
        "        return copy.deepcopy(FLAGGED)\n"
        "    return copy.deepcopy(CLEAN)\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", source)


def _setup(tmp_path, name, mode):
    repo_root = tmp_path / name / "repo"
    repo_root.mkdir(parents=True)
    log_path = tmp_path / name / "scan.log"
    _build_corpus(repo_root)
    _write_secret_scanner(repo_root, log_path, mode)
    return repo_root, log_path


def _log_lines(log_path):
    if not log_path.exists():
        return []
    return log_path.read_text(encoding="utf-8").splitlines()


def test_clean_fresh_scan_is_used_not_stored_one(tmp_path):
    repo_root, log_path = _setup(tmp_path, "clean", "clean")
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []
    assert _log_lines(log_path) == [str(repo_root)]
    assert field(report, "secret_scan") == {"flagged": False, "matches": []}
    comp = field(report, "components")["comp-plain"]
    assert field(comp, "secret_scan") == STORED_SECRET_SCAN


def test_flagged_fresh_scan_makes_not_ready(tmp_path):
    repo_root, log_path = _setup(tmp_path, "flagged", "flagged")
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan flagged: a/b.py:3 AWS Access Key"
    ]


def test_failed_scan_is_reported_not_raised(tmp_path):
    repo_root, log_path = _setup(tmp_path, "raises", "raise")
    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "secret_scan") is None
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan unavailable: RuntimeError: boom"
    ]


def test_precondition_error_never_calls_scan(tmp_path):
    repo_root, log_path = _setup(tmp_path, "precondition", "clean")
    _write(
        repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py",
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    return {'impacted': [], 'precondition_error': "
        + repr("corpus is not lint-clean")
        + "}\n",
    )
    report = provenance_tracker.check_readiness(repo_root, ["comp-plain"])

    assert _log_lines(log_path) == []
    assert field(report, "secret_scan") is None