# hotdocs-criterion: sha256:f177236b99ea44bff79bd8d0536c8f20a628999fef966b58d08ca653e7ec959c
"""AC-PROV-024 (covers R-PROV-022): the manifest's assets and drivers are
the verification_report's, copied verbatim, and [] when the report is null
or has no such field."""

import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _manifest_paths(repo_root):
    root = Path(repo_root)
    return [
        root / "gen" / SLUG / ".provenance.json",
        root / "verification" / SLUG / ".provenance.json",
    ]


def _read_manifests(repo_root):
    manifests = []
    for path in _manifest_paths(repo_root):
        assert path.is_file(), "manifest not written at " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def _inputs(generation_result, verification_report):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": generation_result,
        "verification_report": verification_report,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _base_report():
    return {
        "component_id": COMPONENT_ID,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "overall": "pass",
    }


def test_assets_and_drivers_copied_verbatim(tmp_path):
    assets = [
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": "sha256:d1",
            "adapter_sha256": "sha256:a1",
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }
    ]
    drivers = [
        {
            "name": "fake",
            "definition_sha256": None,
            "adapter_sha256": "sha256:a2",
            "versions": {"fakedrv": "2.0"},
            "lockfile_sha256": None,
        }
    ]
    report = _base_report()
    report["assets"] = copy.deepcopy(assets)
    report["drivers"] = copy.deepcopy(drivers)

    generation_result = {"files": {"foo.py": "x = 1\n"}}
    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(generation_result, report), tmp_path
    )

    manifests = _read_manifests(tmp_path)
    assert len(manifests) == 2
    for manifest in manifests:
        assert manifest["assets"] == assets
        assert manifest["drivers"] == drivers


def test_report_without_assets_or_drivers_gives_empty_lists(tmp_path):
    report = _base_report()
    assert "assets" not in report and "drivers" not in report

    generation_result = {"files": {"foo.py": "x = 1\n"}}
    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(generation_result, report), tmp_path
    )

    for manifest in _read_manifests(tmp_path):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []


def test_null_report_with_no_files_gives_empty_lists(tmp_path):
    generation_result = {"files": {}}
    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(generation_result, None), tmp_path
    )

    for manifest in _read_manifests(tmp_path):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []