# hotdocs-criterion: sha256:b9a333498502a450f5c193ca51a5eb4bce17296519607f6ba91f39c09bce7f7c
"""AC-TRACK-024 (covers R-TRACK-017): an `environment unavailable` miss gives
its environment_error, or `unknown error` when the field is missing."""

from pathlib import Path

import provenance_tracker


DASH = "\u2014"
ERROR = "browser environment: launching chromium failed: exit code 1"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write_corpus(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True)
    (comp_dir / "component.md").write_text(
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
    )


def write_secret_scanner(repo_root, log_path):
    d = repo_root / "gen" / "secret-scanner"
    d.mkdir(parents=True)
    src = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def scan(repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(str(repo_root) + '\\n')\n"
        "    return {'flagged': False, 'matches': []}\n"
    )
    (d / "secret_scanner.py").write_text(src)


def write_provenance_checker(repo_root, log_path, result):
    d = repo_root / "gen" / "provenance-checker"
    d.mkdir(parents=True)
    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@1.0.0",
        "verifier": "verifier-orchestrator@2.0.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        "secret_scanner": "secret_scanner@0.0.0",
        "generator": "generator@3.0.0+v11",
    }
    spec_bundle_parts = {"spec": "sha256:" + "1" * 64, "dependency_code": "sha256:" + "2" * 64}
    assets = [{
        "kind": "python", "path": ".",
        "definition_sha256": None, "adapter_sha256": "sha256:" + "3" * 64,
        "versions": {"python": "3.12.4"}, "lockfile_sha256": None,
    }]
    sealed_result = {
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
    src = (
        "from types import SimpleNamespace\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "RESULT = " + repr(result) + "\n"
        "GATE_VERSIONS = " + repr(gate_versions) + "\n"
        "PARTS = " + repr(spec_bundle_parts) + "\n"
        "ASSETS = " + repr(assets) + "\n"
        "SEALED_RESULT = " + repr(sealed_result) + "\n"
        "BUNDLE_HASH = " + repr("sha256:" + "4" * 64) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(line + '\\n')\n"
        "\n"
        "def current_sealed_key(component_id, repo_root):\n"
        "    _log('current_sealed_key ' + str(component_id))\n"
        "    return None\n"
        "\n"
        "def current_provenance_key(component_id, repo_root):\n"
        "    _log('current_provenance_key ' + str(component_id))\n"
        "    return SimpleNamespace(\n"
        "        spec_bundle_hash=BUNDLE_HASH,\n"
        "        spec_bundle_parts=dict(PARTS),\n"
        "        gate_versions=dict(GATE_VERSIONS),\n"
        "        assets=[dict(a) for a in ASSETS],\n"
        "        drivers=[],\n"
        "    )\n"
        "\n"
        "def check_provenance(component_id, spec_bundle_hash, gate_versions, repo_root, spec_bundle_parts=None):\n"
        "    _log('check_provenance ' + str(component_id))\n"
        "    return dict(RESULT)\n"
        "\n"
        "def check_sealed_provenance(component_id, repo_root):\n"
        "    _log('check_sealed_provenance ' + str(component_id))\n"
        "    return dict(SEALED_RESULT)\n"
    )
    (d / "provenance_checker.py").write_text(src)


def run(tmp_path, result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "checker.log"
    scan_log = tmp_path / "scan.log"
    write_corpus(repo_root)
    write_provenance_checker(repo_root, log_path, result)
    write_secret_scanner(repo_root, scan_log)
    report = provenance_tracker.check_readiness(repo_root)
    assert log_path.is_file()
    assert "check_provenance comp-foo" in log_path.read_text().splitlines()
    return report


def test_environment_unavailable_gives_environment_error(tmp_path):
    result = {
        "hit": False,
        "reason": "environment unavailable",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": ERROR,
    }
    report = run(tmp_path, result)
    expected = (
        "comp-foo: environment unavailable (" + ERROR + ") " + DASH
        + " the record was not compared; run hotdocs verify again once the environment works"
    )
    assert list(field(report, "not_ready_reasons")) == [expected]
    assert field(report, "ready") is False


def test_environment_unavailable_without_error_field_gives_unknown_error(tmp_path):
    result = {
        "hit": False,
        "reason": "environment unavailable",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
    }
    report = run(tmp_path, result)
    expected = (
        "comp-foo: environment unavailable (unknown error) " + DASH
        + " the record was not compared; run hotdocs verify again once the environment works"
    )
    assert list(field(report, "not_ready_reasons")) == [expected]
    assert field(report, "ready") is False