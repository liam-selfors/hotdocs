# hotdocs-criterion: sha256:1e7b847b1dfe929c54d7a0db0df487a01217d1c3ad252d44aa11f90f4d95ceee
import json
from pathlib import Path

import provenance_writer


def make_inputs():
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


def read_manifests(repo_root):
    gen_path = Path(repo_root) / "gen" / "foo" / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / "foo" / ".provenance.json"
    assert gen_path.is_file(), "missing " + str(gen_path)
    assert ver_path.is_file(), "missing " + str(ver_path)
    return (
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    )


def test_verification_run_id_is_deterministic(tmp_path):
    root_a = tmp_path / "a"
    root_a.mkdir()
    provenance_writer.write_provenance("comp-foo", make_inputs(), root_a)
    gen_a, ver_a = read_manifests(root_a)

    assert gen_a["verification_run_id"] == "foo-attempt-2"
    assert ver_a["verification_run_id"] == "foo-attempt-2"

    root_b = tmp_path / "b"
    root_b.mkdir()
    provenance_writer.write_provenance("comp-foo", make_inputs(), root_b)
    gen_b, ver_b = read_manifests(root_b)

    assert gen_b["verification_run_id"] == gen_a["verification_run_id"]
    assert ver_b["verification_run_id"] == ver_a["verification_run_id"]
    assert gen_b["verification_run_id"] == "foo-attempt-2"


def test_verification_run_id_same_repo_root_rerun(tmp_path):
    provenance_writer.write_provenance("comp-foo", make_inputs(), tmp_path)
    first_gen, first_ver = read_manifests(tmp_path)

    provenance_writer.write_provenance("comp-foo", make_inputs(), tmp_path)
    second_gen, second_ver = read_manifests(tmp_path)

    assert first_gen["verification_run_id"] == "foo-attempt-2"
    assert second_gen["verification_run_id"] == first_gen["verification_run_id"]
    assert second_ver["verification_run_id"] == first_ver["verification_run_id"]
    assert second_ver["verification_run_id"] == "foo-attempt-2"