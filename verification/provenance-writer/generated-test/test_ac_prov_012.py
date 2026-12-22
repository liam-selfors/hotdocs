# hotdocs-criterion: sha256:279153d03fe3485c32257928018da4f7a912190f2995aa70d96a230ca5834d17
import json
from pathlib import Path

import provenance_writer


def _minimal_inputs(component_id):
    return {
        "component_id": component_id,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _different_inputs(component_id):
    return {
        "component_id": component_id,
        "generation_result": {
            "component_id": component_id,
            "spec_bundle_hash": "sha256:" + "b" * 64,
            "model": "claude-other-model",
            "prompt_version": "v99",
            "cache_hit": False,
            "files": {},
            "model_call_error": {"category": "network", "message": "boom"},
            "refused": None,
            "retry_feedback": ["R-BAR-002"],
            "mode": "agentic",
            "transcript_sha256": None,
            "turns": 7,
            "tool_calls": 3,
            "isolation": "sandbox",
            # An extra field an input might carry; it must never become
            # the manifest's pipeline_version.
            "pipeline_version": "v-from-generation-result",
        },
        "verification_report": None,
        "license_scan_result": {"component_id": component_id, "blocked": False},
        "secret_scan_result": {"scope": "full", "flagged": False, "matches": []},
        "provenance_hit": True,
        "attempts": 3,
        "attempt_history": [
            {
                "number": 1,
                "outcome": "verification_failed",
                "retry_feedback": [],
                "error_category": None,
                "failed_requirements": ["R-BAR-002"],
                "transcript_sha256": None,
            }
        ],
        "gate_versions": {
            "compiler": "9.9.9",
            "pipeline": "v-from-gate-versions",
            "pipeline_version": "v-from-gate-versions",
        },
        "spec_bundle_parts": {
            "spec": "sha256:" + "c" * 64,
            "dependency_code": "sha256:" + "d" * 64,
        },
        "pipeline_version": "v-from-inputs",
    }


def _read_manifests(repo_root, slug):
    gen_path = repo_root / "gen" / slug / ".provenance.json"
    ver_path = repo_root / "verification" / slug / ".provenance.json"
    assert gen_path.is_file(), gen_path
    assert ver_path.is_file(), ver_path
    return (
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    )


def test_pipeline_version_is_the_module_constant_for_any_inputs(tmp_path):
    expected = provenance_writer.PIPELINE_VERSION
    assert isinstance(expected, str)

    root_a = tmp_path / "repo-a"
    root_b = tmp_path / "repo-b"
    root_a.mkdir()
    root_b.mkdir()

    provenance_writer.write_provenance(
        "comp-foo", _minimal_inputs("comp-foo"), root_a
    )
    provenance_writer.write_provenance(
        "comp-bar", _different_inputs("comp-bar"), root_b
    )

    a_gen, a_ver = _read_manifests(root_a, "foo")
    b_gen, b_ver = _read_manifests(root_b, "bar")

    # The inputs really did differ in what the manifests record.
    assert a_gen["attempts"] != b_gen["attempts"]
    assert a_gen["provenance_hit"] != b_gen["provenance_hit"]

    for manifest in (a_gen, a_ver, b_gen, b_ver):
        assert "pipeline_version" in manifest
        assert isinstance(manifest["pipeline_version"], str)

    assert a_gen["pipeline_version"] == b_gen["pipeline_version"]
    assert a_ver["pipeline_version"] == b_ver["pipeline_version"]

    for manifest in (a_gen, a_ver, b_gen, b_ver):
        assert manifest["pipeline_version"] == expected

    for leaked in (
        "v-from-generation-result",
        "v-from-gate-versions",
        "v-from-inputs",
        "v99",
    ):
        assert b_gen["pipeline_version"] != leaked or expected == leaked


def test_pipeline_version_same_across_calls_in_one_repo_root(tmp_path):
    expected = provenance_writer.PIPELINE_VERSION

    provenance_writer.write_provenance(
        "comp-alpha", _minimal_inputs("comp-alpha"), tmp_path
    )
    provenance_writer.write_provenance(
        "comp-beta", _different_inputs("comp-beta"), tmp_path
    )

    alpha_gen, alpha_ver = _read_manifests(tmp_path, "alpha")
    beta_gen, beta_ver = _read_manifests(tmp_path, "beta")

    assert alpha_gen["pipeline_version"] == beta_gen["pipeline_version"] == expected
    assert alpha_ver["pipeline_version"] == beta_ver["pipeline_version"] == expected