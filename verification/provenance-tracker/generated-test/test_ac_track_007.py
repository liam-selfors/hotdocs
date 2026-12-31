# hotdocs-criterion: sha256:b44a86104eae43d785d8d9fbe6392ad0fc18c2cf5834615aa4976b733b98bb46
import json
from pathlib import Path

import duckdb

import provenance_tracker


COMPONENT_ID = "comp-foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _failed_generation_result():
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


def test_ac_track_007_failed_generation_record_readable_by_duckdb(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    generation_result = _failed_generation_result()

    record = provenance_tracker.write_attempt_record(
        COMPONENT_ID,
        generation_result,
        None,
        "sha256:h",
        repo_root,
    )

    # The returned record has generation populated and verification null.
    assert field(record, "component_id") == COMPONENT_ID
    returned_generation = field(record, "generation")
    assert returned_generation is not None
    assert field(record, "verification") is None
    assert field(returned_generation, "model_call_error") == {
        "category": "network",
        "message": "down",
    }

    # Exactly one AttemptRecord file is written under the component's directory.
    attempts_dir = repo_root / ".hotdocs" / "attempts" / COMPONENT_ID
    assert attempts_dir.is_dir()
    files = sorted(attempts_dir.glob("*.json"))
    assert len(files) == 1

    on_disk = json.loads(files[0].read_text(encoding="utf-8"))
    assert on_disk["component_id"] == COMPONENT_ID
    assert on_disk["generation"] is not None
    assert on_disk["generation"] == generation_result
    assert "verification" in on_disk
    assert on_disk["verification"] is None

    # duckdb's read_json over the directory returns one matching row.
    pattern = str(attempts_dir / "*.json").replace("'", "''")
    con = duckdb.connect()
    try:
        rows = con.execute(
            "SELECT component_id, verification IS NULL, generation IS NULL "
            "FROM read_json('" + pattern + "')"
        ).fetchall()
    finally:
        con.close()

    assert len(rows) == 1
    component_id, verification_is_null, generation_is_null = rows[0]
    assert component_id == COMPONENT_ID
    assert verification_is_null is True
    assert generation_is_null is False