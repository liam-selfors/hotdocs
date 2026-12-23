# hotdocs-criterion: sha256:149dbfa551bdaa159f71d1babcd492364d59efc6c1e51d776728e14a8df89127
"""AC-PROVCHECK-005: a spec_bundle_hash match on a manifest whose
verification_report has an llm-judge-kind criterion is a hit when
VAR-TRUST-JUDGE-PROVENANCE is true (R-PROVCHECK-002)."""

import hashlib
import json
from pathlib import Path

import provenance_checker


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PK = "sha256:" + "a" * 64
H = "sha256:" + "1" * 64


def _write_python_adapter(repo_root: Path) -> str:
    adapter_dir = repo_root / "gen" / "kind-python"
    adapter_dir.mkdir(parents=True, exist_ok=True)
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    source = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    data = source.encode("utf-8")
    (adapter_dir / "kind_python.py").write_bytes(data)
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _write_component_md(repo_root: Path) -> None:
    comp_dir = repo_root / "specs" / "components" / "foo"
    comp_dir.mkdir(parents=True, exist_ok=True)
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
    (comp_dir / "component.md").write_text(text, encoding="utf-8")


def _write_manifest(repo_root: Path, pa: str) -> dict:
    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    verification_report = {
        "criteria": [
            {
                "id": "AC-FOO-001",
                "covers": "R-FOO-001",
                "kind": "llm-judge",
                "result": "pass",
                "rationale": "judged fine",
            }
        ]
    }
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
        "verification_report": verification_report,
        "license_scan": {},
        "secret_scan": {},
        "assets": [python_entry],
        "drivers": [],
        "code_files": {},
    }
    data = json.dumps(manifest, indent=2).encode("utf-8")
    for top in ("gen", "verification"):
        d = repo_root / top / "foo"
        d.mkdir(parents=True, exist_ok=True)
        (d / ".provenance.json").write_bytes(data)
    return manifest


def test_ac_provcheck_005_llm_judge_hash_match_hits_when_trusted(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    pa = _write_python_adapter(repo_root)
    _write_component_md(repo_root)
    _write_manifest(repo_root, pa)

    # The test sets VAR_TRUST_JUDGE_PROVENANCE itself; monkeypatch removes
    # it (restores the prior state) afterwards.
    monkeypatch.setenv("VAR_TRUST_JUDGE_PROVENANCE", "true")

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)

    assert field(result, "hit") is True, (
        "expected a hit, got reason " + repr(field(result, "reason"))
    )