# hotdocs-criterion: sha256:a6301d77fafdb9373ab48c13c591ae4cf8036517986268e0ed01f67d9f9a6562
import hashlib
import json
from pathlib import Path

import provenance_checker


ENV_NAME = "VAR_TRUST_JUDGE_PROVENANCE"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sha256_of_bytes(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_repo(repo_root):
    """Plant comp-foo, the fake python adapter and a manifest whose
    verification_report has an llm-judge-kind criterion. Returns H."""
    packages = "sha256:" + "a" * 64
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": packages},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    adapter_source = (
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
    adapter_path = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write(adapter_path, adapter_source)
    adapter_sha = _sha256_of_bytes(adapter_path.read_bytes())

    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": adapter_sha,
        "versions": {"python": "3.12.4", "packages": packages},
        "lockfile_sha256": None,
    }

    component_md = (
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
    _write(repo_root / "specs" / "components" / "foo" / "component.md", component_md)

    spec_bundle_hash = "sha256:" + "b" * 64

    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {
                "id": "AC-FOO-001",
                "covers": "R-FOO-001",
                "kind": "llm-judge",
                "result": "pass",
            }
        ],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }
    license_scan = {
        "component_id": "comp-foo",
        "gate_version": "ls@1",
        "evaluated": False,
        "reason": "no-reference-corpus",
        "similarity_score": None,
        "block_threshold": None,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    secret_scan = {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    manifest = {
        "spec_bundle_hash": spec_bundle_hash,
        "spec_bundle_parts": None,
        "model_pin": None,
        "prompt_version": None,
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": None,
            "transcript_sha256": None,
            "turns": None,
            "tool_calls": None,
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
        "license_scan": license_scan,
        "secret_scan": secret_scan,
        "assets": [python_entry],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }
    manifest_bytes = json.dumps(manifest, indent=2).encode("utf-8")
    for rel in ("gen/foo/.provenance.json", "verification/foo/.provenance.json"):
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(manifest_bytes)

    return spec_bundle_hash


def _check(repo_root, spec_bundle_hash):
    return provenance_checker.check_provenance(
        "comp-foo", spec_bundle_hash, {}, repo_root
    )


def test_llm_judge_manifest_hits_when_trust_var_true(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    h = _build_repo(repo_root)

    monkeypatch.setenv(ENV_NAME, "true")

    result = _check(repo_root, h)

    assert field(result, "hit") is True, (
        "expected a hit, got reason " + repr(field(result, "reason"))
    )


def test_llm_judge_manifest_hits_when_trust_var_absent(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    h = _build_repo(repo_root)

    monkeypatch.delenv(ENV_NAME, raising=False)

    result = _check(repo_root, h)

    assert field(result, "hit") is True, (
        "expected a hit (absent variable means true), got reason "
        + repr(field(result, "reason"))
    )