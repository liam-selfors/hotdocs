# hotdocs-criterion: sha256:9b991a2ecefd35b07ce104e7ff45babffcb773338c338b123184d67babd7f734
import hashlib
import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "ab" * 32
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _sha(path):
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


def _plant_python_adapter(repo_root):
    src = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return {\n"
        "        'ok': True,\n"
        "        'reason': '',\n"
        "        'versions': {'python': " + repr("3.12.4") + ", 'packages': " + repr(PK) + "},\n"
        "        'lockfile_sha256': None,\n"
        "        'interpreter': " + repr("/fake/python") + ",\n"
        "    }\n"
    )
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write(path, src)
    return path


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
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", text)


def _manifest(gate_versions, assets):
    return {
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
        "gate_versions": gate_versions,
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": {"criteria": []},
        "license_scan": {},
        "secret_scan": {},
        "assets": assets,
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }


def _write_manifest(repo_root, manifest):
    text = json.dumps(manifest, indent=2, sort_keys=False)
    _write(repo_root / "gen" / "foo" / ".provenance.json", text)
    _write(repo_root / "verification" / "foo" / ".provenance.json", text)


def _build_repo(tmp_path, manifest_gate_versions):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    adapter = _plant_python_adapter(repo_root)
    _plant_component(repo_root)
    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha(adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    _write_manifest(repo_root, _manifest(manifest_gate_versions, [p_entry]))
    return repo_root


def test_ac_provcheck_008_gate_version_mismatch_is_miss_despite_hash_match(tmp_path):
    repo_root = _build_repo(tmp_path, {"license_scanner": "1.0.0"})

    result = provenance_checker.check_provenance(
        "comp-foo",
        H,
        {"license_scanner": "2.0.0"},
        repo_root,
    )

    assert field(result, "hit") is False
    # The miss is attributed to the gate versions, not the matching spec hash.
    assert field(result, "reason") in ("gates differ", "gate_versions differ")
    # On a miss, nothing is copied from the stale manifest.
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None


def test_ac_provcheck_008_control_same_manifest_hits_when_gate_versions_match(tmp_path):
    # Control: the identical fixture with matching gate_versions hits, so the
    # miss above is caused by the gate_versions difference alone.
    repo_root = _build_repo(tmp_path, {"license_scanner": "1.0.0"})

    result = provenance_checker.check_provenance(
        "comp-foo",
        H,
        {"license_scanner": "1.0.0"},
        repo_root,
    )

    assert field(result, "hit") is True
    assert field(result, "reason") is None