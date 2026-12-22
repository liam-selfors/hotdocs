# hotdocs-criterion: sha256:b2bcb369bff2cdd7fd028f29bf8d1cd39ea170beeca59cad160cca8e1c821899
"""AC-TRACK-017: a non-sealed component's check_provenance miss gives exactly
one not_ready_reasons entry naming the miss's reason (R-TRACK-017)."""

from pathlib import Path

import provenance_tracker


DASH = "\u2014"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(tmp_path, check_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    checker_log = log_dir / "checker.log"
    scan_log = log_dir / "scan.log"

    # The corpus: the one component comp-foo, not sealed, realizing nothing.
    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )

    # provenance-checker stand-in.
    checker_src = (
        "from pathlib import Path\n"
        "\n"
        "_LOG = " + repr(str(checker_log)) + "\n"
        "_RESULT = " + repr(check_result) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:" + "a" * 64) + "\n"
        "        self.spec_bundle_parts = " + repr({"spec": "sha256:" + "b" * 64, "dependency_code": "sha256:" + "c" * 64}) + "\n"
        "        self.gate_versions = " + repr({
            "compiler": "criterion-compiler@1.0.0",
            "generated_test": "generated_test@1.0.0",
            "verifier": "verifier-orchestrator@2.0.0",
            "license_scanner": "license_scanner@4.0.3+9f2c41ab07de",
            "secret_scanner": "secret_scanner@0.0.0",
            "generator": "generator@3.0.0+v11",
        }) + "\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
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
        "    return dict(_RESULT)\n"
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

    # secret-scanner stand-in: a clean scan.
    scanner_src = (
        "_LOG = " + repr(str(scan_log)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", scanner_src)

    return repo_root, checker_log


def _miss(reason, **extra):
    result = {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_error": None,
    }
    result.update(extra)
    return result


def _run(repo_root, checker_log):
    report = provenance_tracker.check_readiness(repo_root)
    assert checker_log.is_file()
    assert "check_provenance comp-foo" in checker_log.read_text(encoding="utf-8")
    return report


def test_environment_differs_lists_changes(tmp_path):
    repo_root, log = _build_repo(
        tmp_path,
        _miss(
            "environment differs",
            environment_changes=[
                "python: pygments 2.19.2 -> 2.20.0",
                "python: python 3.14.6 -> 3.14",
            ],
        ),
    )
    report = _run(repo_root, log)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (python: pygments 2.19.2 -> 2.20.0; "
        "python: python 3.14.6 -> 3.14) " + DASH
        + " hotdocs generate comp-foo re-verifies the committed code"
    ]


def test_environment_differs_more_than_five_changes(tmp_path):
    changes = ["python: a" + str(i) + " added (1)" for i in range(1, 8)]
    repo_root, log = _build_repo(
        tmp_path, _miss("environment differs", environment_changes=changes)
    )
    report = _run(repo_root, log)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (python: a1 added (1); python: a2 added (1); "
        "python: a3 added (1); python: a4 added (1); python: a5 added (1); and 2 more) "
        + DASH + " hotdocs generate comp-foo re-verifies the committed code"
    ]


def test_environment_differs_without_changes_field(tmp_path):
    # Deliberately no environment_changes field at all.
    repo_root, log = _build_repo(tmp_path, _miss("environment differs"))
    report = _run(repo_root, log)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: environment differs (no details) " + DASH
        + " hotdocs generate comp-foo re-verifies the committed code"
    ]


def test_other_reason_names_spec_state(tmp_path):
    repo_root, log = _build_repo(
        tmp_path, _miss("spec_bundle_hash differs", environment_changes=[])
    )
    report = _run(repo_root, log)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [
        "comp-foo: no provenance for current spec state (spec_bundle_hash differs) "
        + DASH + " run hotdocs generate comp-foo"
    ]