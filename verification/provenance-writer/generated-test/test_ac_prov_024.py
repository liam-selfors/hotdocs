# hotdocs-criterion: sha256:9af161c1d0e7b2067f16626fde6c9a556497f028ccdb610865a9220599c1f621
"""AC-PROV-024 (covers R-PROV-022): the manifest's assets and drivers are the
verification_report's, copied verbatim, and [] when the report is null or
has no such field."""

import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _hash(ch):
    return "sha256:" + ch * 64


ASSETS = [
    {
        "kind": "fake",
        "path": "static/a.fake",
        "definition_sha256": _hash("d"),
        "adapter_sha256": _hash("a"),
        "versions": {"fakec": "2.0.0"},
        "lockfile_sha256": None,
    }
]

DRIVERS = [
    {
        "name": "fake",
        "definition_sha256": None,
        "adapter_sha256": _hash("b"),
        "versions": {"fakedrv": "2.0"},
        "lockfile_sha256": None,
    }
]


def _report(**extra):
    report = {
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
        "containment": None,
        "overall": "pass",
    }
    report.update(extra)
    return report


def _inputs(verification_report, files):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": _hash("e"),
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
        Path(repo_root) / "gen" / SLUG / ".provenance.json",
        Path(repo_root) / "verification" / SLUG / ".provenance.json",
    ]
    out = []
    for p in paths:
        assert p.is_file(), "manifest not written at " + str(p)
        out.append(json.loads(p.read_text(encoding="utf-8")))
    return out


def test_assets_and_drivers_copied_verbatim(tmp_path):
    report = _report(assets=copy.deepcopy(ASSETS), drivers=copy.deepcopy(DRIVERS))
    inputs = _inputs(report, {"foo.py": "x = 1\n"})

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    manifests = _manifests(tmp_path)
    assert len(manifests) == 2
    for manifest in manifests:
        assert manifest["assets"] == ASSETS
        assert manifest["drivers"] == DRIVERS


def test_report_without_assets_or_drivers_gives_empty_lists(tmp_path):
    report = _report()
    assert "assets" not in report and "drivers" not in report
    inputs = _inputs(report, {"foo.py": "x = 1\n"})

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    for manifest in _manifests(tmp_path):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []


def test_report_with_null_assets_and_drivers_gives_empty_lists(tmp_path):
    report = _report(assets=None, drivers=None)
    inputs = _inputs(report, {"foo.py": "x = 1\n"})

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    for manifest in _manifests(tmp_path):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []


def test_null_report_with_no_files_gives_empty_lists(tmp_path):
    inputs = _inputs(None, {})

    provenance_writer.write_provenance(COMPONENT_ID, inputs, tmp_path)

    for manifest in _manifests(tmp_path):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []