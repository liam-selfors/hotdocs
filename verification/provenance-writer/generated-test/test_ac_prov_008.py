# hotdocs-criterion: sha256:ac3858658cc60ab0c772090e83cf09015bbfb483dfa0749f8bcfe29ee7ab74c5
"""AC-PROV-008: generated_at is this component's own write time (R-PROV-008)."""

import json
import re
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

import provenance_writer


INTERNAL_TIMESTAMP = "1999-03-04T05:06:07Z"
GENERATED_AT_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generation_result_dict():
    # A GenerationResult with no candidate files, carrying several unrelated
    # internal timestamps under names an upstream component might use.
    return {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {},
        "model_call_error": {"category": "network", "message": "unreachable"},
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


def _inputs(generation_result):
    return {
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "gate_versions": {},
    }


def _parse(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


@pytest.mark.parametrize("shape", ["dict", "object"])
def test_generated_at_is_own_write_time_not_upstream_timestamp(tmp_path, shape):
    gr = _generation_result_dict()
    if shape == "object":
        gr = SimpleNamespace(**gr)

    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    before = datetime.now(timezone.utc).replace(microsecond=0)
    provenance_writer.write_provenance("comp-foo", _inputs(gr), repo_root)
    after = datetime.now(timezone.utc).replace(microsecond=0)

    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        generated_at = field(manifest, "generated_at")

        assert isinstance(generated_at, str)
        assert GENERATED_AT_PATTERN.match(generated_at), generated_at
        assert generated_at != INTERNAL_TIMESTAMP

        written = _parse(generated_at)
        assert before <= written <= after, (
            "generated_at " + generated_at + " is outside the write window "
            + before.isoformat() + " .. " + after.isoformat()
        )