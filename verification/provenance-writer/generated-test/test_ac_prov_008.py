# hotdocs-criterion: sha256:a0e14376269a93200eb79d3f1b915aadf2d507e08afba23308f5fe78da0f6e21
"""AC-PROV-008: generated_at is this component's own write time (R-PROV-008)."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

import provenance_writer


GENERATED_AT_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _now_seconds():
    return datetime.now(timezone.utc).replace(microsecond=0)


def _parse(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _inputs(component_id, internal_ts):
    generation_result = {
        "component_id": component_id,
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {},
        "model_call_error": None,
        "refused": "sealed-component",
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
        # Unrelated internal timestamps an upstream component might carry.
        "generated_at": internal_ts,
        "timestamp": internal_ts,
        "created_at": internal_ts,
        "stored_at": internal_ts,
        "written_at": internal_ts,
    }
    return {
        "component_id": component_id,
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }


@pytest.mark.parametrize(
    "internal_ts",
    ["2001-02-03T04:05:06Z", "2099-12-31T23:59:59Z"],
)
def test_generated_at_is_own_write_time(tmp_path, internal_ts):
    repo_root = Path(tmp_path)
    component_id = "comp-foo"

    before = _now_seconds()
    provenance_writer.write_provenance(component_id, _inputs(component_id, internal_ts), repo_root)
    after = _now_seconds()

    for path in (
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ):
        assert path.is_file(), "manifest not written at " + str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        generated_at = manifest["generated_at"]

        assert isinstance(generated_at, str)
        assert GENERATED_AT_PATTERN.match(generated_at), generated_at
        assert generated_at != internal_ts, (
            "generated_at copied the upstream internal timestamp " + repr(internal_ts)
        )
        written = _parse(generated_at)
        assert before <= written <= after, (
            "generated_at " + repr(generated_at) + " is not within the write window ["
            + before.isoformat() + ", " + after.isoformat() + "]"
        )