# hotdocs-criterion: sha256:d5be6d2d876761ead1f09cd97cdefc158a8fb5ce80883f3ab7d93087313e8bfd
"""AC-PROV-012: pipeline_version is the component's own constant, never input-derived."""

import json

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _inputs_one():
    return {
        "component_id": "comp-alpha",
        "generation_result": {
            "component_id": "comp-alpha",
            "spec_bundle_hash": "sha256:" + "a" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v1",
            "cache_hit": False,
            "files": {},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {"compiler": "1.0.0"},
        "spec_bundle_parts": None,
    }


def _inputs_two():
    return {
        "component_id": "comp-beta-gamma",
        "generation_result": {
            "component_id": "comp-beta-gamma",
            "spec_bundle_hash": "sha256:" + "b" * 64,
            "model": "other-model-9",
            "prompt_version": "v99",
            "cache_hit": False,
            "files": {},
            "model_call_error": {"category": "network", "message": "down"},
            "refused": None,
            "retry_feedback": ["R-BETA-001"],
            "mode": "agentic",
            "transcript_sha256": "sha256:" + "c" * 64,
            "turns": 7,
            "tool_calls": 3,
            "isolation": "sandbox",
            # Extra key that must never leak into the manifest's pipeline_version.
            "pipeline_version": "from-generation-result",
        },
        "verification_report": None,
        "license_scan_result": {"evaluated": False, "reason": "no-reference-corpus"},
        "secret_scan_result": {"scope": "full", "flagged": False, "matches": []},
        "provenance_hit": True,
        "attempts": 3,
        "attempt_history": [
            {
                "number": 1,
                "outcome": "model_call_error",
                "retry_feedback": [],
                "error_category": "network",
                "failed_requirements": [],
                "transcript_sha256": None,
            }
        ],
        "gate_versions": {
            "compiler": "9.9.9",
            "license_scanner": "k-gram@2.0.0",
            "pipeline": "from-gate-versions",
            "pipeline_version": "from-gate-versions",
        },
        "spec_bundle_parts": {
            "spec": "sha256:" + "d" * 64,
            "dependency_code": "sha256:" + "e" * 64,
        },
        "pipeline_version": "from-inputs",
    }


def _read_manifests(repo_root, slug):
    out = []
    for sub in ("gen", "verification"):
        path = repo_root / sub / slug / ".provenance.json"
        assert path.is_file(), "missing manifest: " + str(path)
        out.append(json.loads(path.read_text(encoding="utf-8")))
    return out


def test_ac_prov_012_pipeline_version_is_own_constant(tmp_path):
    constant = provenance_writer.PIPELINE_VERSION
    assert isinstance(constant, str) and constant

    root_one = tmp_path / "one"
    root_two = tmp_path / "two"
    root_one.mkdir()
    root_two.mkdir()

    provenance_writer.write_provenance("comp-alpha", _inputs_one(), root_one)
    provenance_writer.write_provenance("comp-beta-gamma", _inputs_two(), root_two)

    manifests_one = _read_manifests(root_one, "alpha")
    manifests_two = _read_manifests(root_two, "beta-gamma")

    versions_one = [field(m, "pipeline_version") for m in manifests_one]
    versions_two = [field(m, "pipeline_version") for m in manifests_two]

    for v in versions_one + versions_two:
        assert isinstance(v, str)
        assert v == constant

    assert versions_one[0] == versions_two[0]
    assert "from-" not in versions_two[0]

    # The constant is still the same after both writes: not derived from inputs.
    assert provenance_writer.PIPELINE_VERSION == constant