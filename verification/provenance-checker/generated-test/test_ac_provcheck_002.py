# hotdocs-criterion: sha256:0832fdb0b7ea857b9c7a5de1c737ac2da867149ef9c5a4859f17449a8b18a80a
"""AC-PROVCHECK-002: a manifest whose spec_bundle_hash differs from the
supplied one is a definitive miss: hit is false and verification_report,
license_scan and secret_scan are all null (R-PROVCHECK-003)."""

import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
H = "sha256:" + "1" * 64
OTHER = "sha256:" + "2" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _plant_python_adapter(repo_root):
    source = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr({
            "ok": True,
            "reason": "",
            "versions": {"python": "3.12.4", "packages": PK},
            "lockfile_sha256": None,
            "interpreter": "/fake/python",
        }) + "\n"
    )
    return _write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


def _plant_component(repo_root):
    text = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component.\n"
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", text)


def _plant_manifest(repo_root, python_entry):
    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
    }
    _write(
        repo_root / "gen" / "foo" / ".provenance.json",
        json.dumps(manifest, indent=2),
    )


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    adapter = _plant_python_adapter(repo_root)
    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha(adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    _plant_component(repo_root)
    _plant_manifest(repo_root, python_entry)
    return repo_root


def test_different_spec_bundle_hash_is_a_definitive_miss(tmp_path):
    repo_root = _build_repo(tmp_path)
    assert (repo_root / "gen" / "foo" / ".provenance.json").is_file()
    assert OTHER != H

    result = provenance_checker.check_provenance("comp-foo", OTHER, {}, repo_root)

    assert field(result, "hit") is False
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_different_spec_bundle_hash_miss_with_bare_slug(tmp_path):
    repo_root = _build_repo(tmp_path)

    result = provenance_checker.check_provenance("foo", OTHER, {}, repo_root)

    assert field(result, "hit") is False
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None