# hotdocs-criterion: sha256:3ed6bb4fdbb2dfb310297960d6da109c043614d0d45a685fa0c7282004f51b59
import hashlib
import json
from pathlib import Path

import pytest

import provenance_checker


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


def _fake_python_adapter_source():
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    return (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr({"generator": "", "test_author": ""}) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
        "\n"
        "\n"
        "def layout_errors(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def surface(asset_file):\n"
        "    return {" + repr("names") + ": []}\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
        "\n"
        "\n"
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
    )


def _component_md():
    return (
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


def _build_repo(repo_root, spec_bundle_hash, gate_versions):
    adapter = _write(
        repo_root / "gen" / "kind-python" / "kind_python.py",
        _fake_python_adapter_source(),
    )
    _write(repo_root / "specs" / "components" / "foo" / "component.md", _component_md())

    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha256_file(adapter),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {
                "id": "AC-FOO-002",
                "covers": "R-FOO-002",
                "kind": "generated-test",
                "result": "pass",
                "test_authoring": {
                    "model": "gpt-5",
                    "seed": 0,
                    "prompt_version": "v1",
                    "cache_hit": False,
                },
            },
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
        "interface_drift": False,
        "mutation_score": 0.87,
        "mutation_error": None,
        "assets": [python_entry],
        "drivers": [],
        "overall": "pass",
    }
    license_scan = {
        "component_id": "comp-foo",
        "gate_version": gate_versions["license_scanner"],
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.12,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    secret_scan = {
        "scope": "full",
        "gate_version": gate_versions["secret_scanner"],
        "flagged": False,
        "matches": [],
        "allowed": [
            {"rule_id": "AWS Access Key", "file": "verification/foo/test_x.py", "line": 3}
        ],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }

    manifest = {
        "spec_bundle_hash": spec_bundle_hash,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v11",
        "retry_feedback": None,
        "generation": {
            "mode": "single",
            "generator_version": gate_versions["generator"],
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "attempts": 1,
        "attempt_history": [
            {
                "number": 1,
                "outcome": "passed",
                "retry_feedback": [],
                "error_category": None,
                "failed_requirements": [],
                "transcript_sha256": None,
            }
        ],
        "pipeline_version": "v1",
        "gate_versions": dict(gate_versions),
        "provenance_hit": False,
        "generated_at": "2026-11-02T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report,
        "license_scan": license_scan,
        "secret_scan": secret_scan,
        "assets": [python_entry],
        "drivers": [],
    }
    _write(repo_root / "gen" / "foo" / ".provenance.json", json.dumps(manifest, indent=2))
    return manifest


@pytest.mark.parametrize("trust_judge", [None, "false", "true"])
def test_ac_provcheck_001_hash_match_without_llm_judge_is_verbatim_hit(
    tmp_path, monkeypatch, trust_judge
):
    if trust_judge is None:
        monkeypatch.delenv("VAR_TRUST_JUDGE_PROVENANCE", raising=False)
    else:
        monkeypatch.setenv("VAR_TRUST_JUDGE_PROVENANCE", trust_judge)

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    spec_bundle_hash = "sha256:" + hashlib.sha256(b"foo-bundle").hexdigest()
    gate_versions = {
        "compiler": "criterion-compiler@1.0.0",
        "generated_test": "generated_test@3.0.0",
        "verifier": "verifier-orchestrator@4.0.0",
        "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        "secret_scanner": "secret_scanner@3.1.0+detect-secrets.1.5.0",
        "generator": "generator@3.2.0+v12",
    }
    manifest = _build_repo(repo_root, spec_bundle_hash, gate_versions)

    # Precondition: the committed report holds no llm-judge-kind criterion.
    assert all(c["kind"] != "llm-judge" for c in manifest["verification_report"]["criteria"])

    result = provenance_checker.check_provenance(
        "comp-foo", spec_bundle_hash, dict(gate_versions), repo_root
    )

    assert field(result, "hit") is True, field(result, "reason")
    assert field(result, "reason") is None

    committed = json.loads(
        (repo_root / "gen" / "foo" / ".provenance.json").read_text(encoding="utf-8")
    )
    assert field(result, "verification_report") == committed["verification_report"]
    assert field(result, "license_scan") == committed["license_scan"]
    assert field(result, "secret_scan") == committed["secret_scan"]