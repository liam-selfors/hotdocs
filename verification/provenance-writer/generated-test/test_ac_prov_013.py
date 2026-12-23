# hotdocs-criterion: sha256:619518a7614d928836a21553b0f9c79128ae29b8a6450b30282549574e759ac6
"""AC-PROV-013: verification_run_id is "<slug>-attempt-<attempts>", deterministic."""

import json
from pathlib import Path

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _inputs():
    return {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 2,
        "gate_versions": {},
    }


def _read_manifests(repo_root):
    gen_path = Path(repo_root) / "gen" / "foo" / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / "foo" / ".provenance.json"
    assert gen_path.is_file(), "manifest missing at " + str(gen_path)
    assert ver_path.is_file(), "manifest missing at " + str(ver_path)
    return (
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    )


def test_verification_run_id_is_slug_attempt_n(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance("comp-foo", _inputs(), repo_root)

    gen_manifest, ver_manifest = _read_manifests(repo_root)
    assert field(gen_manifest, "verification_run_id") == "foo-attempt-2"
    assert field(ver_manifest, "verification_run_id") == "foo-attempt-2"


def test_verification_run_id_is_identical_across_runs(tmp_path):
    repo_a = tmp_path / "a"
    repo_b = tmp_path / "b"
    repo_a.mkdir()
    repo_b.mkdir()

    provenance_writer.write_provenance("comp-foo", _inputs(), repo_a)
    first_gen, first_ver = _read_manifests(repo_a)

    provenance_writer.write_provenance("comp-foo", _inputs(), repo_b)
    second_gen, second_ver = _read_manifests(repo_b)

    assert field(first_gen, "verification_run_id") == field(second_gen, "verification_run_id")
    assert field(first_ver, "verification_run_id") == field(second_ver, "verification_run_id")
    assert field(first_gen, "verification_run_id") == "foo-attempt-2"

    # Running again into the same repo_root also yields the same id.
    provenance_writer.write_provenance("comp-foo", _inputs(), repo_a)
    third_gen, third_ver = _read_manifests(repo_a)
    assert field(third_gen, "verification_run_id") == field(first_gen, "verification_run_id")
    assert field(third_ver, "verification_run_id") == field(first_ver, "verification_run_id")