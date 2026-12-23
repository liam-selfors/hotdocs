# hotdocs-criterion: sha256:3b404511aa8fa1ab5f219ad174e828fa40b0f372822b01ebe91b6e0489ea76e2
import json
from pathlib import Path

import pytest

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _hash(ch):
    return "sha256:" + ch * 64


def _inputs(verification_report, files):
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {"files": files},
        "verification_report": verification_report,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _read_manifests(repo_root):
    paths = [
        Path(repo_root) / "gen" / SLUG / ".provenance.json",
        Path(repo_root) / "verification" / SLUG / ".provenance.json",
    ]
    manifests = []
    for p in paths:
        assert p.is_file(), "manifest not written at " + str(p)
        manifests.append(json.loads(p.read_text(encoding="utf-8")))
    return manifests


def test_assets_and_drivers_copied_verbatim(tmp_path):
    assets = [
        {
            "kind": "fake",
            "path": "static/a.fake",
            "definition_sha256": _hash("d"),
            "adapter_sha256": _hash("a"),
            "versions": {"fakec": "2.0.0"},
            "lockfile_sha256": None,
        }
    ]
    drivers = [
        {
            "name": "fake",
            "definition_sha256": None,
            "adapter_sha256": _hash("b"),
            "versions": {"fakedrv": "2.0"},
            "lockfile_sha256": None,
        }
    ]
    report = {
        "component_id": COMPONENT_ID,
        "criteria": [],
        "requirement_results": {},
        "overall": "pass",
        "assets": json.loads(json.dumps(assets)),
        "drivers": json.loads(json.dumps(drivers)),
    }
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(report, {"foo.py": "x = 1\n"}), repo_root
    )

    for manifest in _read_manifests(repo_root):
        assert manifest["assets"] == assets
        assert manifest["drivers"] == drivers
        # Key order within each entry is kept as well.
        assert list(manifest["assets"][0].keys()) == list(assets[0].keys())
        assert list(manifest["drivers"][0].keys()) == list(drivers[0].keys())


def test_report_without_assets_or_drivers_gives_empty_lists(tmp_path):
    report = {
        "component_id": COMPONENT_ID,
        "criteria": [],
        "requirement_results": {},
        "overall": "pass",
    }
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(report, {"foo.py": "x = 1\n"}), repo_root
    )

    for manifest in _read_manifests(repo_root):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []


def test_null_report_with_no_files_gives_empty_lists(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(
        COMPONENT_ID, _inputs(None, {}), repo_root
    )

    for manifest in _read_manifests(repo_root):
        assert manifest["assets"] == []
        assert manifest["drivers"] == []