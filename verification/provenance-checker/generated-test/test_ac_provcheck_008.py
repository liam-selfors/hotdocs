# hotdocs-criterion: sha256:8c923a5e60c1bca5e75c9eabc370b593112228190e7f4722604804f719a96e99
import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write_fake_python_adapter(repo_root):
    d = repo_root / "gen" / "kind-python"
    d.mkdir(parents=True, exist_ok=True)
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    path = d / "kind_python.py"
    path.write_text(src, encoding="utf-8")
    return path


def _write_component(repo_root):
    d = repo_root / "specs" / "components" / "foo"
    d.mkdir(parents=True, exist_ok=True)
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
    )
    (d / "component.md").write_text(text, encoding="utf-8")


def _write_manifest(repo_root, assets):
    d = repo_root / "gen" / "foo"
    d.mkdir(parents=True, exist_ok=True)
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
        "gate_versions": {"license_scanner": "1.0.0"},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": [],
    }
    (d / ".provenance.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def test_ac_provcheck_008_gate_version_mismatch_is_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    adapter_path = _write_fake_python_adapter(repo_root)
    _write_component(repo_root)

    P = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha(adapter_path),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    _write_manifest(repo_root, [P])

    result = provenance_checker.check_provenance(
        "comp-foo",
        H,
        {"license_scanner": "2.0.0"},
        repo_root,
    )

    # Then: the result's hit is false, even though spec_bundle_hash matches.
    assert field(result, "hit") is False

    reason = field(result, "reason")
    assert reason != "no manifest"
    assert reason != "spec_bundle_hash differs"
    assert reason in ("gate_versions differ", "gates differ")

    # A miss never carries the manifest's results.
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None