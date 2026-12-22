# hotdocs-criterion: sha256:c237be0effdfa976f6dbc44d0cb595fbc08edc99304a0fa4c36b15fba0ae3f8d
"""AC-TRACK-007: a failed generation (model_call_error populated, no
VerificationReport) still gets exactly one AttemptRecord written under
.hotdocs/attempts/<component_id>/, with generation populated,
verification null, and the file queryable by DuckDB's read_json."""

import json
from pathlib import Path

import pytest

import provenance_tracker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-foo"


def _generation_result():
    return {
        "component_id": COMPONENT_ID,
        "model": "anthropic:claude-sonnet-5",
        "prompt_version": "v1",
        "files": [],
        "model_call_error": {"category": "network", "message": "connection refused"},
    }


def test_ac_track_007_failed_generation_writes_record_with_null_verification(tmp_path):
    repo_root = Path(tmp_path)
    generation = _generation_result()

    record = provenance_tracker.write_attempt_record(
        COMPONENT_ID,
        generation,
        None,
        "sha256:" + "a" * 64,
        repo_root,
    )

    # Exactly one file written under .hotdocs/attempts/<component_id>/
    attempts_dir = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    assert attempts_dir.is_dir()
    files = [p for p in attempts_dir.iterdir() if p.is_file()]
    assert len(files) == 1, files
    record_path = files[0]

    # Plain JSON with generation populated and verification null
    on_disk = json.loads(record_path.read_text(encoding="utf-8"))
    assert isinstance(on_disk, dict)
    assert on_disk["component_id"] == COMPONENT_ID
    assert on_disk["spec_bundle_hash"] == "sha256:" + "a" * 64
    assert on_disk["verification"] is None
    assert isinstance(on_disk["generation"], dict)
    assert on_disk["generation"]["model_call_error"] == {
        "category": "network",
        "message": "connection refused",
    }
    assert on_disk["generation"]["component_id"] == COMPONENT_ID

    # The returned record mirrors what was written
    assert field(record, "verification") is None
    returned_generation = field(record, "generation")
    assert isinstance(returned_generation, dict)
    assert returned_generation == on_disk["generation"]

    # Queryable via DuckDB's read_json with no bespoke parsing
    duckdb = pytest.importorskip("duckdb")
    quoted = str(record_path).replace("'", "''")
    con = duckdb.connect()
    try:
        rows = con.execute(
            "SELECT component_id, verification IS NULL, generation IS NOT NULL "
            "FROM read_json('" + quoted + "')"
        ).fetchall()
    finally:
        con.close()
    assert rows == [(COMPONENT_ID, True, True)]