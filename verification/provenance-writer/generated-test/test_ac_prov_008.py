# hotdocs-criterion: sha256:92464b476c0bbc216e5818add34085853e3b516734ceb4957f3b50ad1fe1c30d
"""AC-PROV-008: generated_at is this component's own write time (R-PROV-008).

Given a GenerationResult carrying an unrelated internal timestamp,
when write_provenance runs, then generated_at reflects this component's
own write time, not that internal timestamp.
"""

import json
import re
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

import provenance_writer


INTERNAL_TIMESTAMP = "2001-02-03T04:05:06Z"
GENERATED_AT_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"


def _generation_result_dict():
    # A minimal GenerationResult (no candidate files) that also carries
    # unrelated internal timestamps under several plausible names.
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {},
        "model_call_error": {"category": "network", "message": "boom"},
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
        "generated_at": INTERNAL_TIMESTAMP,
        "timestamp": INTERNAL_TIMESTAMP,
        "created_at": INTERNAL_TIMESTAMP,
        "stored_at": INTERNAL_TIMESTAMP,
    }


def _generation_result_object():
    return SimpleNamespace(**_generation_result_dict())


def _inputs(generation_result):
    return {
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {"stored_at": INTERNAL_TIMESTAMP},
        "secret_scan_result": {"stored_at": INTERNAL_TIMESTAMP},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }


def _parse(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "make_generation_result",
    [_generation_result_dict, _generation_result_object],
    ids=["dict", "object"],
)
def test_generated_at_is_own_write_time_not_internal_timestamp(
    tmp_path, make_generation_result
):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    before = datetime.now(timezone.utc).replace(microsecond=0)
    provenance_writer.write_provenance(
        "comp-foo", _inputs(make_generation_result()), repo_root
    )
    after = datetime.now(timezone.utc).replace(microsecond=0)

    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))

        assert "generated_at" in manifest
        generated_at = manifest["generated_at"]
        assert isinstance(generated_at, str)
        assert re.match(GENERATED_AT_PATTERN, generated_at), generated_at

        # Not copied from the upstream internal timestamp.
        assert generated_at != INTERNAL_TIMESTAMP

        # Reflects this component's own write time.
        written = _parse(generated_at)
        assert before <= written <= after, (
            "generated_at " + generated_at + " outside write window ["
            + before.isoformat() + ", " + after.isoformat() + "]"
        )