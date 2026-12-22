# hotdocs-criterion: sha256:c933286af94b5c586b8fb90a8ea2d4230279085950c370e7070c0ca730ee2dbf
import importlib.util
import sys
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


DASH = "\u2014"


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(tmp_path, name, check_result):
    repo_root = tmp_path / name
    repo_root.mkdir(parents=True)
    log_dir = tmp_path / (name + "-logs")
    log_dir.mkdir(parents=True)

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

    checker_log = log_dir / "checker.log"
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
        "        self.spec_bundle_hash = 'sha256:' + 'a' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + 'b' * 64, 'dependency_code': 'sha256:' + 'c' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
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

    scan_log = log_dir / "scan.log"
    scanner_src = (
        "_LOG = " + repr(str(scan_log)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", scanner_src)

    return repo_root, checker_log


def _miss(reason, changes, include_changes=True):
    result = {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
    }
    if include_changes:
        result["environment_changes"] = changes
    return result


CASES = [
    (
        "two-changes",
        _miss(
            "environment differs",
            ["python: pygments 2.19.2 -> 2.20.0", "python: python 3.14.6 -> 3.14"],
        ),
        "comp-foo: environment differs (python: pygments 2.19.2 -> 2.20.0; "
        "python: python 3.14.6 -> 3.14) " + DASH
        + " hotdocs generate comp-foo re-verifies the committed code",
    ),
    (
        "seven-changes",
        _miss(
            "environment differs",
            ["python: a" + str(i) + " added (1)" for i in range(1, 8)],
        ),
        "comp-foo: environment differs (python: a1 added (1); python: a2 added (1); "
        "python: a3 added (1); python: a4 added (1); python: a5 added (1); and 2 more) "
        + DASH + " hotdocs generate comp-foo re-verifies the committed code",
    ),
    (
        "no-changes-field",
        _miss("environment differs", None, include_changes=False),
        "comp-foo: environment differs (no details) " + DASH
        + " hotdocs generate comp-foo re-verifies the committed code",
    ),
    (
        "other-reason",
        _miss("spec_bundle_hash differs", []),
        "comp-foo: no provenance for current spec state (spec_bundle_hash differs) "
        + DASH + " run hotdocs generate comp-foo",
    ),
]


@pytest.mark.parametrize("name,check_result,expected", CASES, ids=[c[0] for c in CASES])
def test_ac_track_017_miss_reason_entry(tmp_path, name, check_result, expected):
    repo_root, checker_log = _build_repo(tmp_path, name, check_result)

    report = provenance_tracker.check_readiness(repo_root)

    assert checker_log.is_file()
    assert "check_provenance comp-foo" in checker_log.read_text(encoding="utf-8")

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [expected]