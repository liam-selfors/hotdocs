# hotdocs-criterion: sha256:d3409dfa507894f88c05fcfa0892441b9ea650766a32ab6d0920474985adb476
"""AC-TRACK-007: a failed generation (model_call_error populated, no
VerificationReport) still yields one AttemptRecord under
.hotdocs/attempts/<component_id>/ with generation populated, verification
null, readable by DuckDB's read_json with no bespoke parsing."""

import dataclasses
import json
from pathlib import Path

import pytest

import provenance_tracker


COMPONENT_ID = "comp-foo"
SPEC_BUNDLE_HASH = "sha256:" + "0" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


@dataclasses.dataclass
class FakeGenerationResult:
    component_id: str
    model: str
    prompt_version: str
    files: list
    model_call_error: dict


def _generation_dict():
    return {
        "component_id": COMPONENT_ID,
        "model": "anthropic:claude-sonnet-5",
        "prompt_version": "v1",
        "files": [],
        "model_call_error": {"category": "network", "message": "connection reset"},
    }


def _generation_dataclass():
    d = _generation_dict()
    return FakeGenerationResult(
        component_id=d["component_id"],
        model=d["model"],
        prompt_version=d["prompt_version"],
        files=d["files"],
        model_call_error=d["model_call_error"],
    )


def _attempt_files(repo_root):
    attempts_dir = Path(repo_root) / ".hotdocs" / "attempts" / COMPONENT_ID
    assert attempts_dir.is_dir(), "no directory " + str(attempts_dir)
    return [p for p in attempts_dir.iterdir() if p.is_file()]


def _query_with_duckdb(path):
    try:
        import duckdb  # noqa: F401
    except ImportError:
        return None
    import duckdb

    quoted = "'" + str(path).replace("'", "''") + "'"
    con = duckdb.connect()
    try:
        rows = con.execute(
            "SELECT component_id, spec_bundle_hash, verification IS NULL, "
            "generation IS NULL FROM read_json(" + quoted + ")"
        ).fetchall()
    finally:
        con.close()
    return rows


@pytest.mark.parametrize("make_generation", [_generation_dict, _generation_dataclass])
def test_failed_generation_writes_one_record_with_null_verification(tmp_path, make_generation):
    repo_root = tmp_path
    generation = make_generation()

    record = provenance_tracker.write_attempt_record(
        COMPONENT_ID,
        generation,
        None,
        SPEC_BUNDLE_HASH,
        repo_root,
    )

    files = _attempt_files(repo_root)
    assert len(files) == 1, "expected exactly one AttemptRecord file, got " + repr(files)
    path = files[0]

    # The file is plain JSON: one object, no bespoke parsing needed.
    written = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(written, dict)
    assert written["component_id"] == COMPONENT_ID
    assert written["spec_bundle_hash"] == SPEC_BUNDLE_HASH
    assert written["verification"] is None
    assert "verification" in written

    gen_written = written["generation"]
    assert isinstance(gen_written, dict)
    assert gen_written == _generation_dict()
    assert gen_written["model_call_error"]["message"] == "connection reset"

    # The returned record carries the same plain JSON form, not the input object.
    returned_generation = field(record, "generation")
    assert returned_generation is not generation
    assert isinstance(returned_generation, dict)
    assert returned_generation == gen_written
    assert field(record, "verification") is None
    assert field(record, "component_id") == COMPONENT_ID

    # DuckDB's read_json reads the file directly.
    rows = _query_with_duckdb(path)
    if rows is not None:
        assert len(rows) == 1, "read_json should yield one row, got " + repr(rows)
        component_id, spec_hash, verification_is_null, generation_is_null = rows[0]
        assert component_id == COMPONENT_ID
        assert spec_hash == SPEC_BUNDLE_HASH
        assert verification_is_null is True
        assert generation_is_null is False