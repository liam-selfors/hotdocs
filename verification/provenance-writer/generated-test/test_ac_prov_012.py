# hotdocs-criterion: sha256:cdfde2bcaa794ab1f6b6bbd1946f4b2d3f49829146554e8ae80d70a9c8dc8fd0
import json
from pathlib import Path

import provenance_writer


def _manifest_paths(repo_root, component_id):
    slug = component_id[len("comp-"):]
    return [
        Path(repo_root) / "gen" / slug / ".provenance.json",
        Path(repo_root) / "verification" / slug / ".provenance.json",
    ]


def _read(path):
    assert path.is_file(), "manifest not written at " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_ac_prov_012_pipeline_version_is_module_constant(tmp_path):
    expected = getattr(provenance_writer, "PIPELINE_VERSION")
    assert isinstance(expected, str)

    repo_a = tmp_path / "repo-a"
    repo_b = tmp_path / "repo-b"
    repo_a.mkdir()
    repo_b.mkdir()

    inputs_a = {
        "component_id": "comp-alpha",
        "generation_result": {
            "files": {},
            "spec_bundle_hash": "sha256:" + "a" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v1",
            "retry_feedback": None,
            "mode": "single",
        },
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {"compiler": "1.0.0", "pipeline": "gate-a@9.9.9"},
        # An extra key that a wrong implementation might copy from.
        "pipeline_version": "from-inputs-a",
    }
    inputs_b = {
        "component_id": "comp-beta-two",
        "generation_result": {
            "files": {},
            "spec_bundle_hash": "sha256:" + "b" * 64,
            "model": "other-model",
            "prompt_version": "v99",
            "retry_feedback": ["R-BETA-001"],
            "mode": "agentic",
        },
        "verification_report": None,
        "license_scan_result": {"evaluated": False},
        "secret_scan_result": {"flagged": False},
        "provenance_hit": True,
        "attempts": 3,
        "attempt_history": [
            {"number": 1, "outcome": "failed", "retry_feedback": [],
             "error_category": "other", "failed_requirements": [],
             "transcript_sha256": None},
        ],
        "gate_versions": {"license_scanner": "k-gram@2.0.0", "pipeline": "gate-b@1.2.3"},
        "spec_bundle_parts": {"spec": "sha256:s", "dependency_code": "sha256:d"},
        "pipeline_version": "from-inputs-b",
    }

    provenance_writer.write_provenance("comp-alpha", inputs_a, repo_a)
    provenance_writer.write_provenance("comp-beta-two", inputs_b, repo_b)

    versions = []
    for path in _manifest_paths(repo_a, "comp-alpha") + _manifest_paths(repo_b, "comp-beta-two"):
        manifest = _read(path)
        assert "pipeline_version" in manifest
        versions.append(manifest["pipeline_version"])

    assert all(isinstance(v, str) for v in versions)
    assert len(set(versions)) == 1, versions
    assert versions[0] == expected
    assert versions[0] not in ("from-inputs-a", "from-inputs-b")