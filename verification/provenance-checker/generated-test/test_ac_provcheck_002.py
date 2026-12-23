# hotdocs-criterion: sha256:9e8971965250b8f152e63aa33dfebc8c2a8b5d7d4436ebbfe97fa7ef303b15f1
"""AC-PROVCHECK-002: a different spec_bundle_hash is a definitive miss.

Given gen/foo/.provenance.json exists with spec_bundle_hash H
When check_provenance is called for comp-foo with a different
  spec_bundle_hash
Then the result's hit is false and verification_report, license_scan,
  and secret_scan are all null
"""

import json
from pathlib import Path

import provenance_checker


H = "sha256:" + "a" * 64
OTHER_H = "sha256:" + "b" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
    source = (
        'KIND = "python"\n'
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return "
        + repr(
            {
                "ok": True,
                "reason": "",
                "versions": {"python": "3.12.4", "packages": PK},
                "lockfile_sha256": None,
                "interpreter": "/fake/python",
            }
        )
        + "\n"
    )
    _write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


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


def _manifest():
    return {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": "generator@3.0.0+v11",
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
        "assets": [],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }


def _plant_manifest(repo_root):
    data = json.dumps(_manifest(), indent=2, sort_keys=True)
    _write(repo_root / "gen" / "foo" / ".provenance.json", data)
    _write(repo_root / "verification" / "foo" / ".provenance.json", data)


def test_ac_provcheck_002_different_spec_bundle_hash_is_definitive_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _plant_python_adapter(repo_root)
    _plant_component(repo_root)
    _plant_manifest(repo_root)

    # Sanity: the manifest exists with spec_bundle_hash H.
    manifest_path = repo_root / "gen" / "foo" / ".provenance.json"
    assert manifest_path.is_file()
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["spec_bundle_hash"] == H
    assert OTHER_H != H

    result = provenance_checker.check_provenance("comp-foo", OTHER_H, {}, Path(repo_root))

    assert field(result, "hit") is False
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None