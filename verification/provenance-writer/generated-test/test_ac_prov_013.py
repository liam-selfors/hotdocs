# hotdocs-criterion: sha256:bd09fe4c771b7e7350bab5c0a9ed9ee2489015916d0feafbc7b057c0bcda7048
import json
from pathlib import Path

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def make_inputs():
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


def read_manifests(repo_root):
    gen_path = Path(repo_root) / "gen" / "foo" / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / "foo" / ".provenance.json"
    assert gen_path.is_file(), "missing manifest at " + str(gen_path)
    assert ver_path.is_file(), "missing manifest at " + str(ver_path)
    return (
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    )


def test_verification_run_id_is_slug_attempt_count(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance("comp-foo", make_inputs(), repo_root)

    gen_manifest, ver_manifest = read_manifests(repo_root)
    assert field(gen_manifest, "verification_run_id") == "foo-attempt-2"
    assert field(ver_manifest, "verification_run_id") == "foo-attempt-2"


def test_verification_run_id_is_deterministic_across_runs(tmp_path):
    first_root = tmp_path / "first"
    second_root = tmp_path / "second"
    first_root.mkdir()
    second_root.mkdir()

    provenance_writer.write_provenance("comp-foo", make_inputs(), first_root)
    provenance_writer.write_provenance("comp-foo", make_inputs(), second_root)

    first_gen, first_ver = read_manifests(first_root)
    second_gen, second_ver = read_manifests(second_root)

    first_id = field(first_gen, "verification_run_id")
    second_id = field(second_gen, "verification_run_id")
    assert first_id == second_id
    assert first_id == "foo-attempt-2"
    assert field(first_ver, "verification_run_id") == field(second_ver, "verification_run_id")


def test_verification_run_id_stable_when_rewritten_in_same_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance("comp-foo", make_inputs(), repo_root)
    first_gen, _ = read_manifests(repo_root)

    provenance_writer.write_provenance("comp-foo", make_inputs(), repo_root)
    second_gen, _ = read_manifests(repo_root)

    assert field(first_gen, "verification_run_id") == field(second_gen, "verification_run_id")
    assert field(second_gen, "verification_run_id") == "foo-attempt-2"