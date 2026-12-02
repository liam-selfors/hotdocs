# hotdocs-criterion: sha256:a7f29e141833a5796d8d88aa8e42a1e5830f4850c249edf9f80246af01512bec
import copy
import json
from pathlib import Path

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


def _base_report():
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.9,
        "mutation_error": None,
        "overall": "pass",
    }


def _inputs(verification_report, files):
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
        "attempt_history": [],
        "gate_versions": {},
    }


def _read_manifests(repo_root):
    paths = [
        Path(repo_root) / "gen" / SLUG / ".provenance.json",
        Path(repo_root) / "verification" / SLUG / ".provenance.json",
    ]
    manifests = []
    for p in paths:
        assert p.is_file(), "manifest not written: " + str(p)
        manifests.append(json.loads(p.read_text(encoding="utf-8")))
    return manifests


def test_assets_and_drivers_copied_verbatim(tmp_path):
    report = _base_report()
    report["assets"] = copy.deepcopy(ASSETS)
    report["drivers"] = copy.deepcopy(DRIVERS)
    inputs = _inputs(report, {"foo.py": "x = 1\n"})

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    for manifest in _read_manifests(tmp_path):
        assert manifest["assets"] == ASSETS
        assert manifest["drivers"] == DRIVERS


def test_report_without_assets_or_drivers_keys_gives_empty_lists(tmp_path):
    report = _base_report()
    assert "assets" not in report and "drivers" not in report
    inputs = _inputs(report, {"foo.py": "x = 1\n"})

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    for manifest in _read_manifests(tmp_path):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []


def test_null_report_with_empty_files_gives_empty_lists(tmp_path):
    inputs = _inputs(None, {})

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    for manifest in _read_manifests(tmp_path):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []