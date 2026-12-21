# hotdocs-criterion: sha256:3d81afef1499b2d56bafa4c34057ffe54378514bed4dc3ab84c3ee280b4e4b60
import importlib.util
import sys
from pathlib import Path

import pytest

import provenance_tracker


DASH = "\u2014"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    _write(
        comp_dir / "component.md",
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
    _write(
        comp_dir / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** \u2014 Foo MUST do foo.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: llm-judge\n\nFoo does foo.\n",
    )
    _write(comp_dir / "constraints.md", "# Constraints\n\nNone.\n")


def _write_fake_checker(repo_root, result, log_path):
    source = (
        "LOG = " + repr(str(log_path)) + "\n"
        "RESULT = " + repr(result) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "class _Key:\n"
        "    def __init__(self):\n"
        "        self.spec_bundle_hash = " + repr("sha256:" + "0" * 64) + "\n"
        "        self.spec_bundle_parts = {'spec': " + repr("sha256:" + "1" * 64)
        + ", 'dependency_code': " + repr("sha256:" + "2" * 64) + "}\n"
        "        self.gate_versions = {\n"
        "            'compiler': 'criterion-compiler@1.0.0',\n"
        "            'generated_test': 'generated_test@1.0.0',\n"
        "            'verifier': 'verifier-orchestrator@2.0.0',\n"
        "            'license_scanner': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "            'secret_scanner': 'secret_scanner@0.0.0',\n"
        "            'generator': 'generator@3.0.0+v11',\n"
        "        }\n"
        "        self.assets = [{'kind': 'python', 'path': '.', 'definition_sha256': None,\n"
        "                        'adapter_sha256': " + repr("sha256:" + "3" * 64) + ",\n"
        "                        'versions': {'python': '3.14'}, 'lockfile_sha256': None}]\n"
        "        self.drivers = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'spec_bundle_hash': self.spec_bundle_hash,\n"
        "            'spec_bundle_parts': dict(self.spec_bundle_parts),\n"
        "            'gate_versions': dict(self.gate_versions),\n"
        "            'assets': [dict(a) for a in self.assets],\n"
        "            'drivers': list(self.drivers),\n"
        "        }\n"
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
        "    out = {}\n"
        "    for k, v in RESULT.items():\n"
        "        out[k] = list(v) if isinstance(v, list) else v\n"
        "    return out\n"
        "\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
        "    return {\n"
        "        'hit': False, 'sealed': False, 'reason': 'not_sealed',\n"
        "        'verification_report': None, 'license_scan': None, 'secret_scan': None,\n"
        "        'owners': None, 'source_hash': None, 'written_at': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "provenance-checker" / "provenance_checker.py", source)


def _write_fake_secret_scanner(repo_root, log_path):
    source = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
        "\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    return 'secret_scanner@0.0.0'\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", source)


def _miss(reason, changes, include_changes=True):
    result = {
        "hit": False,
        "reason": reason,
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
    }
    if include_changes:
        result["environment_changes"] = list(changes)
    return result


def _run(tmp_path, result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_corpus(repo_root)
    checker_log = tmp_path / "checker.log"
    scan_log = tmp_path / "scan.log"
    _write_fake_checker(repo_root, result, checker_log)
    _write_fake_secret_scanner(repo_root, scan_log)
    report = provenance_tracker.check_readiness(repo_root)
    assert checker_log.is_file()
    assert "check_provenance comp-foo" in checker_log.read_text(encoding="utf-8")
    return report


SEVEN = [
    "python: a1 added (1)",
    "python: a2 added (1)",
    "python: a3 added (1)",
    "python: a4 added (1)",
    "python: a5 added (1)",
    "python: a6 added (1)",
    "python: a7 added (1)",
]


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
        _miss("environment differs", SEVEN),
        "comp-foo: environment differs (python: a1 added (1); python: a2 added (1); "
        "python: a3 added (1); python: a4 added (1); python: a5 added (1); and 2 more) "
        + DASH + " hotdocs generate comp-foo re-verifies the committed code",
    ),
    (
        "no-changes-field",
        _miss("environment differs", [], include_changes=False),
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
    "result,expected",
    [(c[1], c[2]) for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_ac_track_017_miss_reason_entry(tmp_path, result, expected):
    report = _run(tmp_path, result)
    assert field(report, "ready") is False
    assert list(field(report, "not_ready_reasons")) == [expected]