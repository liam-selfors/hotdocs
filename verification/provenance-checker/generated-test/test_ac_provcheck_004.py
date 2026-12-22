# hotdocs-criterion: sha256:9cadd489d169ac07e07a8705827a27f7df1b65ed8ca3f61876db368fe835f2fe
"""AC-PROVCHECK-004: an llm-judge criterion in the matching manifest, with
VAR-TRUST-JUDGE-PROVENANCE false, makes check_provenance report a miss."""

import hashlib
import json
import os
from pathlib import Path

import provenance_checker


H = "sha256:" + "1" * 64
PK = "sha256:" + "a" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha256_file(path):
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _plant_python_adapter(repo_root):
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    source = (
        'KIND = "python"\n'
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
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
        "verification_report": {
            "component_id": "comp-foo",
            "criteria": [
                {
                    "id": "AC-FOO-001",
                    "covers": "R-FOO-001",
                    "kind": "llm-judge",
                    "result": "pass",
                    "rationale": "looks right",
                }
            ],
            "requirement_results": {"R-FOO-001": "pass"},
            "overall": "pass",
        },
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
    }
    _write(
        repo_root / "gen" / "foo" / ".provenance.json",
        json.dumps(manifest, indent=2),
    )


def test_ac_provcheck_004_llm_judge_untrusted_is_miss(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    adapter_path = _plant_python_adapter(repo_root)
    _plant_component(repo_root)
    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha256_file(adapter_path),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    _plant_manifest(repo_root, python_entry)

    had_previous = "VAR_TRUST_JUDGE_PROVENANCE" in os.environ
    previous = os.environ.get("VAR_TRUST_JUDGE_PROVENANCE")
    os.environ["VAR_TRUST_JUDGE_PROVENANCE"] = "false"
    try:
        result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)
    finally:
        os.environ.pop("VAR_TRUST_JUDGE_PROVENANCE", None)
        if had_previous:
            os.environ["VAR_TRUST_JUDGE_PROVENANCE"] = previous

    assert field(result, "hit") is False
    # A definitive miss carries none of the manifest's fields (R-PROVCHECK-003).
    assert field(result, "verification_report") is None
    assert field(result, "license_scan") is None
    assert field(result, "secret_scan") is None