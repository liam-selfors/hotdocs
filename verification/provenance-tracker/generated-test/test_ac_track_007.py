# hotdocs-criterion: sha256:9d411386d901f10159ab4a55005d49dbf976f64d8b701054d4a285e5b68a09bc
"""AC-TRACK-007: a failed generation (model_call_error populated, no
VerificationReport) still gets exactly one AttemptRecord under
.hotdocs/attempts/<component_id>/, with generation populated and
verification null, readable by DuckDB's read_json with no bespoke parsing.
"""

import json
from pathlib import Path

import pytest

import provenance_tracker


COMPONENT_ID = "comp-foo"
SPEC_BUNDLE_HASH = "sha256:" + "ab" * 32
ERROR_MESSAGE = "auth: 401 from backend"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generation_result():
    return {
        "component_id": COMPONENT_ID,
        "model": "anthropic:claude-sonnet-5",
        "seed": 0,
        "prompt_version": "v11",
        "files": [],
        "model_call_error": {"category": "auth", "message": ERROR_MESSAGE},
    }


def _write(repo_root):
    return provenance_tracker.write_attempt_record(
        COMPONENT_ID,
        _generation_result(),
        None,
        SPEC_BUNDLE_HASH,
        repo_root,
    )


def _attempt_files(repo_root):
    attempts_dir = Path(repo_root) / ".hotdocs" / "attempts" / COMPONENT_ID
    assert attempts_dir.is_dir(), "no attempts directory at " + str(attempts_dir)
    return sorted(p for p in attempts_dir.iterdir() if p.is_file())


def test_failed_generation_writes_one_record_with_null_verification(tmp_path):
    record = _write(tmp_path)

    files = _attempt_files(tmp_path)
    assert len(files) == 1, "expected exactly one AttemptRecord file, got " + repr(files)

    # Plain JSON: one json.loads, nothing bespoke.
    on_disk = json.loads(files[0].read_text(encoding="utf-8"))
    assert isinstance(on_disk, dict)

    assert on_disk["component_id"] == COMPONENT_ID
    assert on_disk["spec_bundle_hash"] == SPEC_BUNDLE_HASH
    assert isinstance(on_disk["attempt_id"], str) and on_disk["attempt_id"]
    assert files[0].name.startswith(on_disk["attempt_id"])
    assert isinstance(on_disk["timestamp"], str) and on_disk["timestamp"]

    assert "verification" in on_disk
    assert on_disk["verification"] is None

    generation = on_disk["generation"]
    assert isinstance(generation, dict)
    assert generation["model_call_error"] == {"category": "auth", "message": ERROR_MESSAGE}
    assert generation["component_id"] == COMPONENT_ID

    # The returned record carries the same plain form as written to disk.
    assert field(record, "verification") is None
    returned_generation = field(record, "generation")
    assert isinstance(returned_generation, dict)
    assert returned_generation == generation
    assert field(record, "component_id") == COMPONENT_ID
    assert field(record, "spec_bundle_hash") == SPEC_BUNDLE_HASH


def test_failed_generation_record_is_queryable_by_duckdb_read_json(tmp_path):
    duckdb = pytest.importorskip("duckdb")

    _write(tmp_path)
    files = _attempt_files(tmp_path)
    assert len(files) == 1

    path_literal = "'" + str(files[0]).replace("'", "''") + "'"
    query = (
        "SELECT component_id, spec_bundle_hash, "
        "verification IS NULL AS verification_is_null, "
        "generation.model_call_error.message AS error_message "
        "FROM read_json(" + path_literal + ")"
    )
    con = duckdb.connect()
    try:
        rows = con.execute(query).fetchall()
    finally:
        con.close()

    assert len(rows) == 1
    component_id, spec_bundle_hash, verification_is_null, error_message = rows[0]
    assert component_id == COMPONENT_ID
    assert spec_bundle_hash == SPEC_BUNDLE_HASH
    assert verification_is_null is True
    assert error_message == ERROR_MESSAGE