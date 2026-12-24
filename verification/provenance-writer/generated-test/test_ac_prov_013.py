# hotdocs-criterion: sha256:ab9a5451d52f4d63e00b3712b230f35360040be9251210e4ccc68e4f692a7156
import json
from pathlib import Path

import provenance_writer


def _inputs():
    return {
        "component_id": "comp-foo",
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 2,
        "attempt_history": [],
        "gate_versions": {},
    }


def _read_manifests(repo_root):
    gen_path = Path(repo_root) / "gen" / "foo" / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / "foo" / ".provenance.json"
    assert gen_path.is_file()
    assert ver_path.is_file()
    gen_manifest = json.loads(gen_path.read_text(encoding="utf-8"))
    ver_manifest = json.loads(ver_path.read_text(encoding="utf-8"))
    return gen_manifest, ver_manifest


def test_verification_run_id_is_slug_attempt_count(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance("comp-foo", _inputs(), repo_root)

    gen_manifest, ver_manifest = _read_manifests(repo_root)
    assert gen_manifest["verification_run_id"] == "foo-attempt-2"
    assert ver_manifest["verification_run_id"] == "foo-attempt-2"


def test_verification_run_id_identical_across_runs(tmp_path):
    first_root = tmp_path / "first"
    second_root = tmp_path / "second"
    first_root.mkdir()
    second_root.mkdir()

    provenance_writer.write_provenance("comp-foo", _inputs(), first_root)
    first_gen, first_ver = _read_manifests(first_root)

    provenance_writer.write_provenance("comp-foo", _inputs(), second_root)
    second_gen, second_ver = _read_manifests(second_root)

    assert first_gen["verification_run_id"] == second_gen["verification_run_id"]
    assert first_ver["verification_run_id"] == second_ver["verification_run_id"]
    assert first_gen["verification_run_id"] == "foo-attempt-2"


def test_verification_run_id_identical_when_rewritten_in_place(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance("comp-foo", _inputs(), repo_root)
    first_gen, _ = _read_manifests(repo_root)

    provenance_writer.write_provenance("comp-foo", _inputs(), repo_root)
    second_gen, second_ver = _read_manifests(repo_root)

    assert first_gen["verification_run_id"] == second_gen["verification_run_id"]
    assert second_ver["verification_run_id"] == "foo-attempt-2"