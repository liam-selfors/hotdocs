# hotdocs-criterion: sha256:48a5672bbae5077ef5ae3a5a0f37df33e5d269be1ebb072a430fc62d58275702
"""AC-PROV-013: verification_run_id is "<slug>-attempt-<attempts>", deterministic (R-PROV-013)."""

import copy
import json
from pathlib import Path

import pytest

import provenance_writer


def _minimal_inputs(component_id, attempts):
    return {
        "component_id": component_id,
        "generation_result": {"files": {}},
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": attempts,
        "gate_versions": {},
    }


def _manifest_paths(repo_root, slug):
    return [
        Path(repo_root) / "gen" / slug / ".provenance.json",
        Path(repo_root) / "verification" / slug / ".provenance.json",
    ]


def _write_and_read(component_id, inputs, repo_root, slug):
    Path(repo_root).mkdir(parents=True, exist_ok=True)
    provenance_writer.write_provenance(component_id, inputs, Path(repo_root))
    manifests = []
    for path in _manifest_paths(repo_root, slug):
        assert path.is_file(), "manifest not written at " + str(path)
        manifests.append(json.loads(path.read_text(encoding="utf-8")))
    return manifests


def test_verification_run_id_is_slug_attempt_n(tmp_path):
    inputs = _minimal_inputs("comp-foo", 2)
    manifests = _write_and_read("comp-foo", inputs, tmp_path / "repo", "foo")
    for manifest in manifests:
        assert manifest["verification_run_id"] == "foo-attempt-2"


def test_same_inputs_give_identical_verification_run_id(tmp_path):
    inputs = _minimal_inputs("comp-foo", 2)

    first = _write_and_read("comp-foo", copy.deepcopy(inputs), tmp_path / "repo-a", "foo")
    second = _write_and_read("comp-foo", copy.deepcopy(inputs), tmp_path / "repo-b", "foo")
    # A second run into the same repo_root as the first, too.
    third = _write_and_read("comp-foo", copy.deepcopy(inputs), tmp_path / "repo-a", "foo")

    ids = [m["verification_run_id"] for m in first + second + third]
    assert ids == ["foo-attempt-2"] * len(ids)
    assert first[0]["verification_run_id"] == second[0]["verification_run_id"]
    assert first[1]["verification_run_id"] == second[1]["verification_run_id"]


@pytest.mark.parametrize(
    "component_id, slug, attempts, expected",
    [
        ("comp-foo", "foo", 1, "foo-attempt-1"),
        ("comp-bar-baz", "bar-baz", 7, "bar-baz-attempt-7"),
        ("comp-x2", "x2", 12, "x2-attempt-12"),
    ],
)
def test_verification_run_id_built_from_slug_and_attempts(
    tmp_path, component_id, slug, attempts, expected
):
    inputs = _minimal_inputs(component_id, attempts)
    manifests = _write_and_read(component_id, inputs, tmp_path / "repo", slug)
    for manifest in manifests:
        assert manifest["verification_run_id"] == expected