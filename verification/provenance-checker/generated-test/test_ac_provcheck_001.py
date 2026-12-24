# hotdocs-criterion: sha256:b518c89e2c6b0e91a41dc5a35d42d5c2829b3fc75d4437d29b3f07c98f02b219
"""AC-PROVCHECK-001 (covers R-PROVCHECK-002).

Given gen/foo/.provenance.json exists with spec_bundle_hash H, and its
verification_report has no llm-judge-kind criteria, when check_provenance
is called for comp-foo with spec_bundle_hash H, then the result's hit is
true and verification_report, license_scan and secret_scan match the
committed manifest exactly.
"""

import copy
import hashlib
import json
from pathlib import Path

import pytest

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


def _plant_fake_python_adapter(repo_root):
    provision_result = {
        "ok": True,
        "reason": "",
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
        "interpreter": "/fake/python",
    }
    guidance_result = {"generator": "", "test_author": ""}
    source = (
        "KIND = " + repr("python") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return " + repr(guidance_result) + "\n"
        "\n"
        "\n"
        "def provision(repo_root):\n"
        "    return " + repr(provision_result) + "\n"
    )
    return _write(repo_root / "gen" / "kind-python" / "kind_python.py", source)


def _plant_component_md(repo_root):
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


def _build_manifest(python_entry):
    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled",
             "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test",
             "result": "pass",
             "test_authoring": {"model": "gpt-5", "seed": 0,
                                "prompt_version": "v1", "cache_hit": False}},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": ["foo.py:12: a < b -> a >= b",
                               "foo.py:30: x + 1 -> x - 1"],
        "assets": [copy.deepcopy(python_entry)],
        "drivers": [],
        "overall": "pass",
    }
    license_scan = {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.0-no-reference-corpus",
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
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    return {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v11",
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": "generator@3.0.0+v11",
                       "transcript_sha256": None, "turns": 1, "tool_calls": 0,
                       "isolation": None},
        "attempts": 1,
        "attempt_history": [{"number": 1, "outcome": "passed", "retry_feedback": [],
                             "error_category": None, "failed_requirements": [],
                             "transcript_sha256": None}],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2026-01-01T00:00:00Z",
        "verification_run_id": "foo-attempt-1",
        "verification_report": verification_report,
        "license_scan": license_scan,
        "secret_scan": secret_scan,
        "assets": [copy.deepcopy(python_entry)],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }


def _plant_manifest(repo_root, manifest):
    text = json.dumps(manifest, indent=2, sort_keys=False) + "\n"
    _write(repo_root / "gen" / "foo" / ".provenance.json", text)
    _write(repo_root / "verification" / "foo" / ".provenance.json", text)


@pytest.mark.parametrize("trust_judge", [None, "false", "true"])
def test_ac_provcheck_001_hash_match_without_llm_judge_is_verbatim_hit(
        tmp_path, monkeypatch, trust_judge):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    # A component with no llm-judge criterion is always a hit, whatever
    # VAR-TRUST-JUDGE-PROVENANCE resolves to.
    if trust_judge is None:
        monkeypatch.delenv("VAR_TRUST_JUDGE_PROVENANCE", raising=False)
    else:
        monkeypatch.setenv("VAR_TRUST_JUDGE_PROVENANCE", trust_judge)

    adapter_path = _plant_fake_python_adapter(repo_root)
    _plant_component_md(repo_root)

    python_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": _sha256_file(adapter_path),
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }
    manifest = _build_manifest(python_entry)
    assert not any(c.get("kind") == "llm-judge"
                   for c in manifest["verification_report"]["criteria"])
    _plant_manifest(repo_root, manifest)

    committed = json.loads(
        (repo_root / "gen" / "foo" / ".provenance.json").read_text(encoding="utf-8"))

    result = provenance_checker.check_provenance(
        "comp-foo", H, {}, repo_root)

    assert field(result, "hit") is True, (
        "expected a hit, got reason " + repr(field(result, "reason")))
    assert field(result, "reason") is None
    assert field(result, "verification_report") == committed["verification_report"]
    assert field(result, "license_scan") == committed["license_scan"]
    assert field(result, "secret_scan") == committed["secret_scan"]