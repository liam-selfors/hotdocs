# hotdocs-criterion: sha256:335645038b3fb36132f30334655b9de7ed2c75fde504a0824acfd9f7f4c637e6
"""AC-PROV-008 (covers R-PROV-008).

Given a GenerationResult carrying an unrelated internal timestamp
When write_provenance runs
Then generated_at reflects this component's own write time, not that
  internal timestamp
"""

import json
import re
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

import provenance_writer


INTERNAL_TIMESTAMP = "2001-02-03T04:05:06Z"
GENERATED_AT_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _generation_result_dict():
    return {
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
        # Unrelated upstream-internal timestamps the writer must not copy.
        "generated_at": INTERNAL_TIMESTAMP,
        "timestamp": INTERNAL_TIMESTAMP,
        "created_at": INTERNAL_TIMESTAMP,
        "stored_at": INTERNAL_TIMESTAMP,
        "written_at": INTERNAL_TIMESTAMP,
    }


def _generation_result_object():
    return SimpleNamespace(**_generation_result_dict())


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


@pytest.mark.parametrize(
    "make_result",
    [_generation_result_dict, _generation_result_object],
    ids=["dict", "object"],
)
def test_generated_at_is_own_write_time_not_upstream_timestamp(tmp_path, make_result):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    before = datetime.now(timezone.utc).replace(microsecond=0)
    provenance_writer.write_provenance("comp-foo", _inputs(make_result()), repo_root)
    after = datetime.now(timezone.utc).replace(microsecond=0)

    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))

        generated_at = manifest["generated_at"]
        assert isinstance(generated_at, str)
        assert GENERATED_AT_PATTERN.match(generated_at), generated_at
        assert generated_at != INTERNAL_TIMESTAMP

        written = _parse(generated_at)
        assert before <= written <= after, (
            "generated_at " + generated_at + " is not within the write window ["
            + before.strftime("%Y-%m-%dT%H:%M:%SZ") + ", "
            + after.strftime("%Y-%m-%dT%H:%M:%SZ") + "]"
        )