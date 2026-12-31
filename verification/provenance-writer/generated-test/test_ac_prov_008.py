# hotdocs-criterion: sha256:7a7bca57358aa36296bf130d2523409be7f3948ed1ff677f6db20d66fe2430d0
"""AC-PROV-008: generated_at is this component's own write time, not an
upstream component's internal timestamp (R-PROV-008)."""

import json
import re
from datetime import datetime, timezone

import provenance_writer


INTERNAL_TIMESTAMP = "2001-02-03T04:05:06Z"
GENERATED_AT_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _now_seconds():
    return datetime.now(timezone.utc).replace(microsecond=0)


def _read_manifest(path):
    assert path.is_file(), "manifest not written at " + str(path)
    return json.loads(path.read_text(encoding="utf-8"))


def test_ac_prov_008_generated_at_is_own_write_time(tmp_path):
    generation_result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": None,
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
        # Unrelated internal timestamps an upstream component might carry.
        "generated_at": INTERNAL_TIMESTAMP,
        "timestamp": INTERNAL_TIMESTAMP,
        "created_at": INTERNAL_TIMESTAMP,
        "stored_at": INTERNAL_TIMESTAMP,
    }
    inputs = {
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }

    before = _now_seconds()
    provenance_writer.write_provenance("comp-foo", inputs, tmp_path)
    after = _now_seconds()

    for path in (
        tmp_path / "gen" / "foo" / ".provenance.json",
        tmp_path / "verification" / "foo" / ".provenance.json",
    ):
        manifest = _read_manifest(path)
        generated_at = manifest["generated_at"]
        assert isinstance(generated_at, str)
        assert GENERATED_AT_PATTERN.match(generated_at), generated_at
        assert generated_at != INTERNAL_TIMESTAMP

        written = datetime.strptime(generated_at, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc
        )
        assert before <= written <= after, (
            "generated_at " + generated_at + " outside write window ["
            + before.isoformat() + ", " + after.isoformat() + "]"
        )