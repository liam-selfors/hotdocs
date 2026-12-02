# hotdocs-criterion: sha256:9bce240030249a3fb286c8e4a8a1d48d8a92f99412a4aba60e81ce1e838b4d5f
import json
from pathlib import Path

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _read_manifests(repo_root, slug):
    gen_path = Path(repo_root) / "gen" / slug / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / slug / ".provenance.json"
    assert gen_path.is_file(), "missing manifest at " + str(gen_path)
    assert ver_path.is_file(), "missing manifest at " + str(ver_path)
    return (
        json.loads(gen_path.read_text(encoding="utf-8")),
        json.loads(ver_path.read_text(encoding="utf-8")),
    )


def test_ac_prov_012_pipeline_version_is_module_constant(tmp_path):
    inputs_one = {
        "component_id": "comp-alpha",
        "generation_result": {
            "component_id": "comp-alpha",
            "spec_bundle_hash": "sha256:" + "1" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {},
            "model_call_error": {"category": "network", "message": "down"},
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
        "gate_versions": {},
        "spec_bundle_parts": None,
    }

    inputs_two = {
        "component_id": "comp-beta-gamma",
        "generation_result": {
            "component_id": "comp-beta-gamma",
            "spec_bundle_hash": "sha256:" + "2" * 64,
            "model": "anthropic:other-model",
            "prompt_version": "v99-pipeline",
            "cache_hit": True,
            "files": {"beta_gamma.py": "x = 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": ["R-BETA-001"],
            "mode": "agentic",
            "transcript_sha256": "sha256:" + "3" * 64,
            "turns": 7,
            "tool_calls": 12,
            "isolation": "sandbox",
        },
        "verification_report": {
            "component_id": "comp-beta-gamma",
            "criteria": [
                {"id": "AC-BETA-001", "covers": "R-BETA-001",
                 "kind": "compiled", "result": "pass"},
            ],
            "requirement_results": {"R-BETA-001": "pass"},
            "interface_drift": False,
            "mutation_score": 0.9,
            "mutation_error": None,
            "assets": [],
            "drivers": [],
            "overall": "pass",
        },
        "license_scan_result": {"component_id": "comp-beta-gamma", "blocked": False},
        "secret_scan_result": {"scope": "full", "flagged": False},
        "provenance_hit": True,
        "attempts": 3,
        "attempt_history": [
            {"number": 1, "outcome": "verification_failed", "retry_feedback": [],
             "error_category": None, "failed_requirements": ["R-BETA-001"],
             "transcript_sha256": None},
        ],
        "gate_versions": {
            "compiler": "9.9.9",
            "pipeline": "pipeline@42.0.0",
            "pipeline_version": "v-from-inputs",
        },
        "spec_bundle_parts": {"spec": "sha256:" + "4" * 64,
                              "dependency_code": "sha256:" + "5" * 64},
    }

    root_one = tmp_path / "one"
    root_two = tmp_path / "two"
    root_one.mkdir()
    root_two.mkdir()

    provenance_writer.write_provenance("comp-alpha", inputs_one, root_one)
    provenance_writer.write_provenance("comp-beta-gamma", inputs_two, root_two)

    gen_one, ver_one = _read_manifests(root_one, "alpha")
    gen_two, ver_two = _read_manifests(root_two, "beta-gamma")

    constant = provenance_writer.PIPELINE_VERSION
    assert isinstance(constant, str)

    versions = [
        gen_one["pipeline_version"],
        ver_one["pipeline_version"],
        gen_two["pipeline_version"],
        ver_two["pipeline_version"],
    ]
    for version in versions:
        assert version == constant
    assert gen_one["pipeline_version"] == gen_two["pipeline_version"]