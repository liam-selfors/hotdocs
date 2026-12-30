# hotdocs-criterion: sha256:c598d78447d95f1109f4771655387461c2c3632717002f2996a51ac84ba0bc09
"""AC-TRACK-007: a failed generation (model_call_error set, no
VerificationReport) still writes one AttemptRecord whose generation is
populated and whose verification is null, readable by duckdb's read_json."""

import json
from pathlib import Path

import duckdb

import provenance_tracker


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generation_result():
    return {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": "sha256:h",
        "model": "m",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {},
        "model_call_error": {"category": "network", "message": "down"},
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }


def test_ac_track_007_failed_generation_writes_record_with_null_verification(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    record = provenance_tracker.write_attempt_record(
        COMPONENT_ID,
        _generation_result(),
        None,
        "sha256:h",
        repo_root,
    )

    # The returned record: generation populated, verification null.
    assert field(record, "component_id") == COMPONENT_ID
    assert field(record, "verification") is None
    returned_generation = field(record, "generation")
    assert returned_generation is not None
    assert field(returned_generation, "model_call_error") == {
        "category": "network",
        "message": "down",
    }

    attempts_dir = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    assert attempts_dir.is_dir()
    files = sorted(p for p in attempts_dir.iterdir() if p.suffix == ".json")
    assert len(files) == 1, files

    # The file on disk: generation populated, verification null.
    on_disk = json.loads(files[0].read_text(encoding="utf-8"))
    assert on_disk["component_id"] == COMPONENT_ID
    assert on_disk["verification"] is None
    assert isinstance(on_disk["generation"], dict)
    assert on_disk["generation"]["model_call_error"] == {
        "category": "network",
        "message": "down",
    }
    assert on_disk["generation"]["files"] == {}

    # duckdb's read_json over the directory's *.json returns one such row.
    glob = str(attempts_dir / "*.json").replace("'", "''")
    con = duckdb.connect()
    try:
        rows = con.execute(
            "SELECT component_id, verification IS NULL, generation IS NULL "
            "FROM read_json('" + glob + "')"
        ).fetchall()
    finally:
        con.close()

    assert len(rows) == 1, rows
    component_id, verification_is_null, generation_is_null = rows[0]
    assert component_id == COMPONENT_ID
    assert verification_is_null is True
    assert generation_is_null is False