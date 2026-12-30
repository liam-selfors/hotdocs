# hotdocs-criterion: sha256:18c1d8e25b2cd4a4d9836e7a916da006ccca32ccbf6e744939407004f7f76636
"""AC-TRACK-017: a non-sealed component's check_provenance miss gives one
not_ready_reasons entry naming the miss's reason (R-TRACK-017)."""

from pathlib import Path

import pytest

import provenance_tracker


DASH = " \u2014 "


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _miss(reason, environment_changes, include_changes=True):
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
        result["environment_changes"] = list(environment_changes)
    return result


def _build_repo(tmp_path, check_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    checker_log = log_dir / "checker.log"
    scan_log = log_dir / "scan.log"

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
        "# Foo\n",
    )

    checker_src = (
        "import json\n"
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
        "        self.spec_bundle_parts = {'spec': 'sha256:s', 'dependency_code': 'sha256:d'}\n"
        "        self.gate_versions = {'verifier': 'v@1'}\n"
        "        self.assets = []\n"
        "        self.drivers = []\n"
        "        self.indirect_code = {}\n"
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
        "    return json.loads(json.dumps(RESULT))\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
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
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", checker_src)

    scanner_src = (
        "LOG = " + repr(str(scan_log)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'ss@1'\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", scanner_src)

    return repo_root, checker_log


CASES = [
    pytest.param(
        _miss(
            "environment differs",
            ["python: pygments 2.19.2 -> 2.20.0", "python: python 3.14.6 -> 3.14"],
        ),
        "comp-foo: environment differs (python: pygments 2.19.2 -> 2.20.0; "
        "python: python 3.14.6 -> 3.14)" + DASH
        + "hotdocs generate comp-foo re-verifies the committed code",
        id="environment-differs-two-changes",
    ),
    pytest.param(
        _miss(
            "environment differs",
            [
                "python: a1 added (1)",
                "python: a2 added (1)",
                "python: a3 added (1)",
                "python: a4 added (1)",
                "python: a5 added (1)",
                "python: a6 added (1)",
                "python: a7 added (1)",
            ],
        ),
        "comp-foo: environment differs (python: a1 added (1); python: a2 added (1); "
        "python: a3 added (1); python: a4 added (1); python: a5 added (1); and 2 more)"
        + DASH + "hotdocs generate comp-foo re-verifies the committed code",
        id="environment-differs-seven-changes",
    ),
    pytest.param(
        _miss("environment differs", [], include_changes=False),
        "comp-foo: environment differs (no details)" + DASH
        + "hotdocs generate comp-foo re-verifies the committed code",
        id="environment-differs-no-changes-field",
    ),
    pytest.param(
        _miss("spec_bundle_hash differs", []),
        "comp-foo: no provenance for current spec state (spec_bundle_hash differs)"
        + DASH + "run hotdocs generate comp-foo",
        id="other-reason",
    ),
]


@pytest.mark.parametrize("check_result, expected_entry", CASES)
def test_ac_track_017_miss_reason_entry(tmp_path, check_result, expected_entry):
    repo_root, checker_log = _build_repo(tmp_path, check_result)

    report = provenance_tracker.check_readiness(repo_root)

    assert checker_log.is_file()
    assert "check_provenance comp-foo" in checker_log.read_text(encoding="utf-8").splitlines()

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [expected_entry]