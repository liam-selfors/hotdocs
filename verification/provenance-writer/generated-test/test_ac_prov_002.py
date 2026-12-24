# hotdocs-criterion: sha256:b1c01379895c47e74fcd551d0e25ffed362c384f132c7e62b056af86832a0ee0
"""AC-PROV-002 (covers R-PROV-002).

Given a GenerationResult with model "claude-sonnet-5", prompt_version "v1",
and retry_feedback ["R-FOO-002"]
When write_provenance runs
Then model_pin is "claude-sonnet-5", prompt_version is "v1",
retry_feedback is ["R-FOO-002"], and no sample_index field is present
anywhere in the written manifest.
"""

import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def _find_key(value, key, pointer="/"):
    """Return the JSON pointers of every object holding `key`, recursively."""
    found = []
    if isinstance(value, dict):
        if key in value:
            found.append(pointer)
        for k, v in value.items():
            child = pointer.rstrip("/") + "/" + str(k)
            found.extend(_find_key(v, key, child))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            child = pointer.rstrip("/") + "/" + str(i)
            found.extend(_find_key(item, key, child))
    return found


def _inputs():
    generation_result = {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": "sha256:" + "a" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {},
        "model_call_error": {"category": "network", "message": "unreachable"},
        "refused": None,
        "retry_feedback": ["R-FOO-002"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
        # An extra field: extra keys are ignored, never written.
        "sample_index": 0,
    }
    return {
        "component_id": COMPONENT_ID,
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [
            {
                "number": 1,
                "outcome": "model_call_error",
                "retry_feedback": ["R-FOO-002"],
                "error_category": "network",
                "failed_requirements": [],
                "transcript_sha256": None,
            }
        ],
        "gate_versions": {},
    }


def test_ac_prov_002_fields_copied_and_no_sample_index(tmp_path):
    repo_root = Path(tmp_path)

    result = provenance_writer.write_provenance(COMPONENT_ID, _inputs(), repo_root)
    assert result is None

    paths = [
        repo_root / "gen" / SLUG / ".provenance.json",
        repo_root / "verification" / SLUG / ".provenance.json",
    ]
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert isinstance(manifest, dict)

        assert manifest["model_pin"] == "claude-sonnet-5"
        assert manifest["prompt_version"] == "v1"
        assert manifest["retry_feedback"] == ["R-FOO-002"]

        holders = _find_key(manifest, "sample_index")
        assert holders == [], (
            "sample_index present in " + str(path) + " at " + repr(holders)
        )