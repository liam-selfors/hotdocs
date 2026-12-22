# hotdocs-criterion: sha256:6baf4a03b93299731e4c6460d9537ff84189de7aebbac0c77f35f44dccd4f67e
"""AC-TRACK-016: check_readiness judges secrets by one fresh secret-scanner
scan(repo_root), never by a component's stored secret_scan (R-TRACK-016)."""

from pathlib import Path

import provenance_tracker


CLEAN = {"flagged": False, "matches": []}
FLAGGED = {
    "flagged": True,
    "matches": [
        {"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key", "risk_tier": "high"}
    ],
}
STORED_SECRET_SCAN = {"flagged": True, "matches": []}


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_corpus(repo_root):
    _write(
        repo_root / "specs" / "components" / "plain" / "component.md",
        "---\n"
        "id: comp-plain\n"
        "title: Plain\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Plain\n"
        "\n"
        "A plain component.\n",
    )


def _write_provenance_checker(repo_root):
    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@2.0.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        "secret_scanner": "secret_scanner@0.0.0",
        "generator": "generator@3.0.0+v11",
    }
    spec_hash = "sha256:" + "a" * 64
    parts = {"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}
    hit = {
        "hit": True,
        "reason": None,
        "verification_report": {"overall": "pass", "requirement_results": {}},
        "license_scan": {"blocked": False},
        "secret_scan": STORED_SECRET_SCAN,
        "environment_changes": [],
    }
    sealed_miss = {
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
    source = (
        "import copy\n"
        "from types import SimpleNamespace\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    return SimpleNamespace(\n"
        "        spec_bundle_hash=" + repr(spec_hash) + ",\n"
        "        spec_bundle_parts=" + repr(parts) + ",\n"
        "        gate_versions=" + repr(gate_versions) + ",\n"
        "        assets=[],\n"
        "        drivers=[],\n"
        "    )\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    return copy.deepcopy(" + repr(hit) + ")\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    return copy.deepcopy(" + repr(sealed_miss) + ")\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", source)


def _write_secret_scanner(repo_root, log_path, mode):
    if mode == "raise":
        body = "    raise RuntimeError(" + repr("boom") + ")\n"
    elif mode == "flagged":
        body = "    return copy.deepcopy(" + repr(FLAGGED) + ")\n"
    else:
        body = "    return copy.deepcopy(" + repr(CLEAN) + ")\n"
    source = (
        "import copy\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        + body +
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    return copy.deepcopy(" + repr(CLEAN) + ")\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return " + repr("secret_scanner@0.0.0") + "\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", source)


def _write_impact_analyzer_precondition(repo_root):
    source = (
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    return {'impacted': [], 'precondition_error': "
        + repr("corpus is not lint-clean")
        + "}\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", source)


def _setup(tmp_path, mode):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "scan.log"
    _write_corpus(repo_root)
    _write_provenance_checker(repo_root)
    _write_secret_scanner(repo_root, log_path, mode)
    return repo_root, log_path


def _log_lines(log_path):
    if not log_path.exists():
        return []
    return log_path.read_text(encoding="utf-8").splitlines()


def test_clean_fresh_scan_is_reported_and_stored_scan_ignored(tmp_path):
    repo_root, log_path = _setup(tmp_path, "clean")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is True
    assert list(field(report, "not_ready_reasons")) == []
    assert _log_lines(log_path) == [str(repo_root)]
    assert field(report, "secret_scan") == {"flagged": False, "matches": []}
    components = field(report, "components")
    assert field(components["comp-plain"], "secret_scan") == STORED_SECRET_SCAN


def test_flagged_fresh_scan_makes_report_not_ready(tmp_path):
    repo_root, log_path = _setup(tmp_path, "flagged")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan flagged: a/b.py:3 AWS Access Key"
    ]
    assert _log_lines(log_path) == [str(repo_root)]


def test_failed_scan_is_reported_unavailable_without_raising(tmp_path):
    repo_root, log_path = _setup(tmp_path, "raise")

    report = provenance_tracker.check_readiness(repo_root)

    assert field(report, "secret_scan") is None
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "secret_scan unavailable: RuntimeError: boom"
    ]


def test_precondition_error_never_calls_scan(tmp_path):
    repo_root, log_path = _setup(tmp_path, "clean")
    _write_impact_analyzer_precondition(repo_root)

    report = provenance_tracker.check_readiness(repo_root, ["comp-plain"])

    assert _log_lines(log_path) == []
    assert field(report, "secret_scan") is None