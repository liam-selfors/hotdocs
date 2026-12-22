# hotdocs-criterion: sha256:311b7f4d38d2f56c63b1e57d892820dc0331016115f6d32818b1e362f9d70729
import json
from pathlib import Path

import pytest

import provenance_writer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _generation_result(extra=None):
    result = {
        "component_id": "comp-foo",
        "spec_bundle_hash": "sha256:" + "0" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v1",
        "cache_hit": False,
        "files": {},
        "model_call_error": {"category": "network", "message": "down"},
        "refused": None,
        "retry_feedback": ["R-FOO-002"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    if extra:
        result.update(extra)
    return result


def _inputs(generation_result):
    return {
        "component_id": "comp-foo",
        "generation_result": generation_result,
        "verification_report": None,
        "license_scan_result": {},
        "secret_scan_result": {},
        "provenance_hit": False,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {},
    }


def _all_keys(value):
    keys = []
    if isinstance(value, dict):
        for k, v in value.items():
            keys.append(k)
            keys.extend(_all_keys(v))
    elif isinstance(value, list):
        for item in value:
            keys.extend(_all_keys(item))
    return keys


def _read_manifests(repo_root):
    paths = [
        repo_root / "gen" / "foo" / ".provenance.json",
        repo_root / "verification" / "foo" / ".provenance.json",
    ]
    manifests = []
    for path in paths:
        assert path.is_file(), "manifest not written at " + str(path)
        text = path.read_text(encoding="utf-8")
        manifests.append((path, text, json.loads(text)))
    return manifests


def _assert_manifest(manifest, text, path):
    assert manifest["model_pin"] == "claude-sonnet-5", path
    assert manifest["prompt_version"] == "v1", path
    assert manifest["retry_feedback"] == ["R-FOO-002"], path
    assert "sample_index" not in _all_keys(manifest), path
    assert "sample_index" not in text, path


def test_ac_prov_002_fields_copied_from_generation_result(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    provenance_writer.write_provenance(
        "comp-foo", _inputs(_generation_result()), repo_root
    )

    for path, text, manifest in _read_manifests(repo_root):
        _assert_manifest(manifest, text, path)


def test_ac_prov_002_sample_index_never_written_even_if_handed(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    gen_result = _generation_result({"sample_index": 3})
    inputs = _inputs(gen_result)
    inputs["sample_index"] = 3

    provenance_writer.write_provenance("comp-foo", inputs, repo_root)

    for path, text, manifest in _read_manifests(repo_root):
        _assert_manifest(manifest, text, path)