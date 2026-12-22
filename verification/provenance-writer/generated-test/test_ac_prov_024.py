# hotdocs-criterion: sha256:232a4667d9a4b55ceb0c248ed1e303998b88932dea10f2598a2a95e8376d5f0f
"""AC-PROV-024 (covers R-PROV-022): the manifest's assets and drivers are the
verification_report's, copied verbatim; [] when the report is null or has no
such field."""

import json

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"

ASSETS = [
    {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": "sha256:d1",
        "adapter_sha256": "sha256:a1",
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
]

DRIVERS = [
    {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": "sha256:a2",
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }
]


def _report(**extra):
    report = {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.9,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 9,
        "mutation_survivors": ["foo.py:1: a -> b"],
        "overall": "pass",
    }
    report.update(extra)
    return report


def _inputs(files, verification_report):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:abc",
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": files,
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": verification_report,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _manifests(repo_root):
    paths = [
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ]
    manifests = []
    for path in paths:
        assert path.is_file(), "manifest not written: " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def test_assets_and_drivers_copied_verbatim(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    report = _report(assets=ASSETS, drivers=DRIVERS)
    inputs = _inputs({"foo.py": "x = 1\n"}, report)

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in _manifests(repo_root):
        assert manifest["assets"] == ASSETS
        assert manifest["drivers"] == DRIVERS


def test_report_without_assets_or_drivers_gives_empty_lists(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    report = _report()
    assert "assets" not in report and "drivers" not in report
    inputs = _inputs({"foo.py": "x = 1\n"}, report)

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in _manifests(repo_root):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []


def test_null_report_with_no_files_gives_empty_lists(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    inputs = _inputs({}, None)

    provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)

    for manifest in _manifests(repo_root):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []