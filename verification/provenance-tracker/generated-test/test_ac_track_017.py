# hotdocs-criterion: sha256:bfa22f5d9ff7c95319f0fd78ddf016464e5d146f612f96b338816c3c3ca7d7a1
"""AC-TRACK-017: a non-sealed component's check_provenance miss gives exactly
one not_ready_reasons entry naming the miss's reason (R-TRACK-017)."""

import pytest

import provenance_tracker


DASH = "\u2014"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    specs = repo_root / "specs"
    _write(
        specs / "glossary.md",
        "# Glossary\n\n- **Foo** \u2014 a test component.\n",
    )
    comp = specs / "components" / "foo"
    _write(
        comp / "component.md",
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
        "A test component.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** \u2014 Foo MUST do its job.\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n"
        "\n"
        "Foo does its job.\n",
    )
    _write(comp / "constraints.md", "# Constraints\n\nNone.\n")


def _write_fake_checker(repo_root, result, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "RESULT = " + repr(result) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "class _ProvenanceKey:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = 'sha256:' + '0' * 64\n"
        "        self.spec_bundle_parts = {'spec': 'sha256:' + '1' * 64,\n"
        "                                  'dependency_code': 'sha256:' + '2' * 64}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.3+9f2c41ab07de',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.',\n"
        "                        'definition_sha256': None,\n"
        "                        'adapter_sha256': 'sha256:' + '3' * 64,\n"
        "                        'versions': {'python': '3.14.6'},\n"
        "                        'lockfile_sha256': None}]\n"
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
        "    return _ProvenanceKey()\n"
        "\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions,\n"
        "                     repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        "    return dict(RESULT)\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None,\n"
        "        'secret_scan': None, 'owners': None, 'source_hash': None,\n"
        "        'written_at': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", src)


def _write_fake_secret_scanner(repo_root, log_path):
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", src)


def _miss(reason, environment_changes=None, include_changes=True):
    result = {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
    }
    if include_changes:
        result["environment_changes"] = list(environment_changes or [])
    return result


CASES = [
    (
        "env-two-changes",
        _miss(
            "environment differs",
            [
                "python: pygments 2.19.2 -> 2.20.0",
                "python: python 3.14.6 -> 3.14",
            ],
        ),
        "comp-foo: environment differs (python: pygments 2.19.2 -> 2.20.0; "
        "python: python 3.14.6 -> 3.14) " + DASH
        + " hotdocs generate comp-foo re-verifies the committed code",
    ),
    (
        "env-seven-changes",
        _miss(
            "environment differs",
            ["python: a" + str(i) + " added (1)" for i in range(1, 8)],
        ),
        "comp-foo: environment differs (python: a1 added (1); python: a2 added (1); "
        "python: a3 added (1); python: a4 added (1); python: a5 added (1); "
        "and 2 more) " + DASH
        + " hotdocs generate comp-foo re-verifies the committed code",
    ),
    (
        "env-no-field",
        _miss("environment differs", include_changes=False),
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


@pytest.mark.parametrize(
    "result,expected_entry",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_ac_track_017_miss_reason_entry(tmp_path, result, expected_entry):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_corpus(repo_root)

    checker_log = tmp_path / "checker.log"
    scan_log = tmp_path / "scan.log"
    _write_fake_checker(repo_root, result, checker_log)
    _write_fake_secret_scanner(repo_root, scan_log)

    report = provenance_tracker.check_readiness(repo_root)

    # The fake checker was really consulted for comp-foo.
    assert checker_log.is_file()
    log_lines = checker_log.read_text(encoding="utf-8").splitlines()
    assert "check_provenance comp-foo" in log_lines

    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [expected_entry]