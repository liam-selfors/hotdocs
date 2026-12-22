# hotdocs-criterion: sha256:c5cf1d3e4de85f44bc3f034ca13f13a9c3df2a0f04589924c639bc8b3bfbc8a4
import json
import os
import re

import pytest

import provenance_writer


SENTINEL = b'{"sentinel": "existing manifest, must stay untouched"}\n'


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def criterion(n, result):
    return {
        "id": "AC-FOO-" + str(n).zfill(3),
        "covers": "R-FOO-" + str(n).zfill(3),
        "kind": "compiled",
        "result": result,
    }


def valid_report():
    return {
        "component_id": "comp-foo",
        "criteria": [criterion(1, "pass"), criterion(2, "pass")],
        "overall": "pass",
    }


def valid_inputs():
    return {
        "component_id": "comp-foo",
        "owners": ["pipeline-team"],
        "source_path": "pipeline/foo/",
        "source_hash": "sha256:" + "a" * 64,
        "verifier_version": "verifier-orchestrator@2.0.0",
        "verification_report": valid_report(),
    }


def snapshot(root):
    files = {}
    for dirpath, _dirnames, filenames in os.walk(str(root)):
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, str(root))
            with open(full, "rb") as fh:
                files[rel] = fh.read()
    return files


def prepare_repo(root):
    # An existing manifest at the valid source_path, which must stay untouched.
    target = root / "pipeline" / "foo"
    target.mkdir(parents=True, exist_ok=True)
    (target / ".sealed-provenance.json").write_bytes(SENTINEL)
    return snapshot(root)


def assert_rejected(root, component_id, inputs):
    before = prepare_repo(root)
    with pytest.raises(provenance_writer.InvalidSealedInputError):
        provenance_writer.write_sealed_provenance(component_id, inputs, root)
    after = snapshot(root)
    assert after == before, "an invalid call wrote or changed files"


# ---------------------------------------------------------------------------
# Inputs not a mapping/object at all, or missing one field
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "inputs",
    [None, [], ["comp-foo"], "comp-foo"],
    ids=["none", "empty-list", "list", "string"],
)
def test_inputs_not_a_mapping_raise(tmp_path, inputs):
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize(
    "missing",
    [
        "component_id",
        "owners",
        "source_path",
        "source_hash",
        "verifier_version",
        "verification_report",
    ],
)
def test_missing_field_raises(tmp_path, missing):
    inputs = valid_inputs()
    del inputs[missing]
    assert_rejected(tmp_path, "comp-foo", inputs)


def test_component_id_argument_mismatch_raises(tmp_path):
    assert_rejected(tmp_path, "comp-bar", valid_inputs())


# ---------------------------------------------------------------------------
# One field changed to an invalid value
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "component_id",
    [5, "Comp-foo", "foo"],
    ids=["int", "capitalised", "no-prefix"],
)
def test_bad_component_id_raises(tmp_path, component_id):
    inputs = valid_inputs()
    inputs["component_id"] = component_id
    assert_rejected(tmp_path, component_id, inputs)


@pytest.mark.parametrize(
    "owners",
    ["pipeline-team", [], [5], ["pipeline-team", ""], ["Pipeline"]],
    ids=["string", "empty", "int-entry", "empty-entry", "uppercase"],
)
def test_bad_owners_raises(tmp_path, owners):
    inputs = valid_inputs()
    inputs["owners"] = owners
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize(
    "source_path",
    [5, "a b/", "../x/", "gen/foo/", "/abs/"],
    ids=["int", "space", "parent", "under-gen", "absolute"],
)
def test_bad_source_path_raises(tmp_path, source_path):
    inputs = valid_inputs()
    inputs["source_path"] = source_path
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize(
    "source_hash",
    [
        5,
        "sha256:" + "a" * 63,
        "sha256:" + "A" * 64,
        "sha1:" + "a" * 64,
    ],
    ids=["int", "63-digits", "uppercase", "sha1-prefix"],
)
def test_bad_source_hash_raises(tmp_path, source_hash):
    inputs = valid_inputs()
    inputs["source_hash"] = source_hash
    assert_rejected(tmp_path, "comp-foo", inputs)


@pytest.mark.parametrize(
    "verifier_version",
    [5, "verifier-orchestrator@2", "other@2.0.0"],
    ids=["int", "short-version", "other-name"],
)
def test_bad_verifier_version_raises(tmp_path, verifier_version):
    inputs = valid_inputs()
    inputs["verifier_version"] = verifier_version
    assert_rejected(tmp_path, "comp-foo", inputs)


# ---------------------------------------------------------------------------
# Bad verification reports
# ---------------------------------------------------------------------------

def _bad_reports():
    ok_overall = valid_report()
    ok_overall["overall"] = "ok"

    int_overall = valid_report()
    int_overall["overall"] = 5

    criteria_not_list = valid_report()
    criteria_not_list["criteria"] = {"AC-FOO-001": "pass"}

    no_result = valid_report()
    entry = criterion(2, "pass")
    del entry["result"]
    no_result["criteria"] = [criterion(1, "pass"), entry]

    pass_with_skipped = valid_report()
    pass_with_skipped["criteria"] = [criterion(1, "pass"), criterion(2, "skipped")]
    pass_with_skipped["overall"] = "pass"

    return [
        ("none", None),
        ("list", [criterion(1, "pass")]),
        ("overall-ok", ok_overall),
        ("overall-int", int_overall),
        ("criteria-not-list", criteria_not_list),
        ("entry-without-result", no_result),
        ("pass-with-skipped", pass_with_skipped),
    ]


@pytest.mark.parametrize(
    "report",
    [r for _, r in _bad_reports()],
    ids=[i for i, _ in _bad_reports()],
)
def test_bad_verification_report_raises(tmp_path, report):
    inputs = valid_inputs()
    inputs["verification_report"] = report
    assert_rejected(tmp_path, "comp-foo", inputs)


# ---------------------------------------------------------------------------
# Valid "fail" reports are written, counting only "pass" entries
# ---------------------------------------------------------------------------

def read_manifest(root, rel_dir):
    path = root / rel_dir / ".sealed-provenance.json"
    assert path.is_file(), "manifest not written at " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_fail_report_is_written(tmp_path):
    inputs = valid_inputs()
    inputs["verification_report"] = {
        "component_id": "comp-foo",
        "criteria": [criterion(1, "fail"), criterion(2, "fail"), criterion(3, "fail")],
        "overall": "fail",
    }
    provenance_writer.write_sealed_provenance("comp-foo", inputs, tmp_path)
    manifest = read_manifest(tmp_path, "pipeline/foo")
    assert manifest["characterization"] == {
        "overall": "fail",
        "criteria_passed": 0,
        "criteria_total": 3,
    }


def test_fail_report_with_skipped_entries_is_written(tmp_path):
    inputs = valid_inputs()
    inputs["verification_report"] = {
        "component_id": "comp-foo",
        "criteria": [
            criterion(1, "pass"),
            criterion(2, "skipped"),
            criterion(3, "fail"),
            criterion(4, "skipped"),
        ],
        "overall": "fail",
    }
    provenance_writer.write_sealed_provenance("comp-foo", inputs, tmp_path)
    manifest = read_manifest(tmp_path, "pipeline/foo")
    assert manifest["characterization"] == {
        "overall": "fail",
        "criteria_passed": 1,
        "criteria_total": 4,
    }


# ---------------------------------------------------------------------------
# source_path without a trailing slash is written unchanged
# ---------------------------------------------------------------------------

def test_source_path_without_trailing_slash_written_unchanged(tmp_path):
    inputs = valid_inputs()
    inputs["source_path"] = "pipeline/foo"
    provenance_writer.write_sealed_provenance("comp-foo", inputs, tmp_path)
    manifest = read_manifest(tmp_path, "pipeline/foo")
    assert manifest["source_path"] == "pipeline/foo"
    assert manifest["component_id"] == "comp-foo"
    assert manifest["kind"] == "sealed-provenance"
    assert manifest["version"] == 1
    assert re.match(
        r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$",
        manifest["written_at"],
    )