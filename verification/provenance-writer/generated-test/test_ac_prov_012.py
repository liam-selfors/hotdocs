# hotdocs-criterion: sha256:25d68b2f4cde76d367e6676b2df9baa3460599eace095866a30b3e9070892a1e
import json
from pathlib import Path

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _read_manifests(repo_root, component_id):
    slug = component_id[len("comp-"):]
    gen_path = Path(repo_root) / "gen" / slug / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / slug / ".provenance.json"
    assert gen_path.is_file(), "missing manifest at " + str(gen_path)
    assert ver_path.is_file(), "missing manifest at " + str(ver_path)
    return (
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    )


def test_ac_prov_012_pipeline_version_is_module_constant(tmp_path):
    expected = provenance_writer.PIPELINE_VERSION
    assert isinstance(expected, str)

    repo_one = tmp_path / "repo-one"
    repo_two = tmp_path / "repo-two"
    repo_one.mkdir()
    repo_two.mkdir()

    inputs_one = {
        "component_id": "comp-alpha",
        "generation_result": {
            "files": {},
            "model": "claude-sonnet-5",
            "prompt_version": "v1",
            "spec_bundle_hash": "sha256:" + "a" * 64,
            "retry_feedback": None,
            "pipeline_version": "not-the-constant-one",
        },
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {"compiler": "1.0.0"},
    }

    inputs_two = {
        "component_id": "comp-beta-gamma",
        "generation_result": {
            "files": {},
            "model": "other-model",
            "prompt_version": "v99",
            "spec_bundle_hash": "sha256:" + "b" * 64,
            "retry_feedback": ["R-BETA-001"],
            "mode": "agentic",
            "pipeline_version": "also-not-the-constant",
        },
        "verification_report": None,
        "license_scan_result": {"evaluated": False, "pipeline_version": "x"},
        "secret_scan_result": {"flagged": False},
        "provenance_hit": True,
        "attempts": 3,
        "gate_versions": {
            "generator": "generator@9.9.9",
            "pipeline_version": "v-injected",
        },
        "pipeline_version": "v-top-level-injected",
        "testing_hash": "sha256:" + "c" * 64,
    }

    provenance_writer.write_provenance("comp-alpha", inputs_one, repo_one)
    provenance_writer.write_provenance("comp-beta-gamma", inputs_two, repo_two)

    gen_one, ver_one = _read_manifests(repo_one, "comp-alpha")
    gen_two, ver_two = _read_manifests(repo_two, "comp-beta-gamma")

    for manifest in (gen_one, ver_one, gen_two, ver_two):
        assert "pipeline_version" in manifest

    pv_values = [
        gen_one["pipeline_version"],
        ver_one["pipeline_version"],
        gen_two["pipeline_version"],
        ver_two["pipeline_version"],
    ]

    # Both manifests' pipeline_version fields are identical...
    assert gen_one["pipeline_version"] == gen_two["pipeline_version"]
    assert ver_one["pipeline_version"] == ver_two["pipeline_version"]
    assert len(set(pv_values)) == 1

    # ...and equal this component's own version constant.
    for value in pv_values:
        assert value == expected

    # Sanity: the inputs really did differ and were written.
    assert gen_one["attempts"] == 1
    assert gen_two["attempts"] == 3
    assert gen_one["provenance_hit"] is False
    assert gen_two["provenance_hit"] is True