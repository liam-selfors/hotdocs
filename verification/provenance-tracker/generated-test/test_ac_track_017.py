# hotdocs-criterion: sha256:2d3b743f94d80fcdd1b3d9298ac3a1f922599ce8cbdca68abada83b5c64f0983
"""AC-TRACK-017: a non-sealed component whose check_provenance is a miss adds
exactly one not_ready_reasons entry giving the miss's reason (R-TRACK-017)."""

from pathlib import Path

import provenance_tracker


DASH = "\u2014"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _miss(reason, environment_changes=None, include_changes=True):
    result = {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }
    if include_changes:
        result["environment_changes"] = list(environment_changes or [])
    return result


def _build_repo(tmp_path, check_result):
    repo_root = tmp_path / "repo"
    log_dir = tmp_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    checker_log = log_dir / "checker.log"
    scan_log = log_dir / "scan.log"

    # The corpus: the one component comp-foo.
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

    checker_src = (
        "import copy\n"
        "\n"
        "LOG = " + repr(str(checker_log)) + "\n"
        "RESULT = " + repr(check_result) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:h'\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:s", "dependency_code": "sha256:d"}) + "\n"
        "        self.gate_versions = " + repr({"verifier": "v@1"}) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = " + repr({}) + "\n"
        "        self.testing_hash = 'sha256:e'\n"
        "\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + str(component_id))\n"
        "    return None\n"
        "\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + str(component_id))\n"
        "    return _Key()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        "    return copy.deepcopy(RESULT)\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
        "    return " + repr({
            "hit": False,
            "sealed": False,
            "reason": "not_sealed",
            "verification_report": None,
            "license_scan": None,
            "secret_scan": None,
            "owners": None,
            "source_hash": None,
            "written_at": None,
        }) + "\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)

    scanner_src = (
        "LOG = " + repr(str(scan_log)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return " + repr({"flagged": False, "matches": []}) + "\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", scanner_src)

    return repo_root, checker_log


def _run(tmp_path, check_result):
    repo_root, checker_log = _build_repo(tmp_path, check_result)
    report = provenance_tracker.check_readiness(repo_root)
    assert checker_log.is_file(), "the provenance-checker stand-in was never called"
    assert "check_provenance comp-foo" in checker_log.read_text(encoding="utf-8")
    return report


def test_environment_differs_lists_changes(tmp_path):
    report = _run(
        tmp_path,
        _miss(
            "environment differs",
            ["python: pygments 2.19.2 -> 2.20.0", "python: python 3.14.6 -> 3.14"],
        ),
    )
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (python: pygments 2.19.2 -> 2.20.0; "
        "python: python 3.14.6 -> 3.14) " + DASH
        + " hotdocs generate comp-foo re-verifies the committed code"
    ]


def test_environment_differs_more_than_five_changes(tmp_path):
    changes = ["python: a" + str(i) + " added (1)" for i in range(1, 8)]
    report = _run(tmp_path, _miss("environment differs", changes))
    expected = (
        "comp-foo: environment differs (python: a1 added (1); python: a2 added (1); "
        "python: a3 added (1); python: a4 added (1); python: a5 added (1); and 2 more) "
        + DASH + " hotdocs generate comp-foo re-verifies the committed code"
    )
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [expected]


def test_environment_differs_without_changes_field(tmp_path):
    report = _run(tmp_path, _miss("environment differs", include_changes=False))
    expected = (
        "comp-foo: environment differs (no details) " + DASH
        + " hotdocs generate comp-foo re-verifies the committed code"
    )
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [expected]


def test_other_reason_says_no_provenance(tmp_path):
    report = _run(tmp_path, _miss("spec_bundle_hash differs", []))
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: no provenance for current spec state (spec_bundle_hash differs) "
        + DASH + " run hotdocs generate comp-foo"
    ]