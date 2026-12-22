# hotdocs-criterion: sha256:503e8a4cb7858b5e0fc94e754aee976aabfd99e88b45699ed1fd4cebc8063b50
import copy
import hashlib
import json
from pathlib import Path

import provenance_checker


PK = "sha256:" + "a" * 64
H = "sha256:" + "1" * 64


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _as_plain(value):
    if value is None or isinstance(value, (dict, list, str, int, float, bool)):
        return value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    return value


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _plant_python_adapter(repo_root):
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
        "def asset_runner(asset_file):\n"
        "    def run(entry, args):\n"
        "        return None\n"
        "    return run\n"
        "\n"
        "\n"
        "def strength_sites(asset_file):\n"
        "    return []\n"
        "\n"
        "\n"
        "def apply_site(asset_file, site):\n"
        "    return None\n"
    )
    path = repo_root / "gen" / "kind-python" / "kind_python.py"
    _write(path, source)
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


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


def test_ac_provcheck_001_hash_match_without_llm_judge_is_verbatim_hit(tmp_path, monkeypatch):
    # Even with judge provenance distrusted, a component without llm-judge
    # criteria is honored unconditionally.
    monkeypatch.setenv("VAR_TRUST_JUDGE_PROVENANCE", "false")

    repo_root = tmp_path / "repo"
    repo_root.mkdir()

    pa = _plant_python_adapter(repo_root)
    _plant_component_md(repo_root)

    p_entry = {
        "kind": "python",
        "path": ".",
        "definition_sha256": None,
        "adapter_sha256": pa,
        "versions": {"python": "3.12.4", "packages": PK},
        "lockfile_sha256": None,
    }

    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "generated-test", "result": "pass",
             "test_authoring": {"model": "gpt-5", "seed": 0, "prompt_version": "v1",
                                "cache_hit": False}},
        ],
        "requirement_results": {"R-FOO-001": "pass", "R-FOO-002": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": ["foo.py:12: a < b -> a >= b", "foo.py:30: x + 1 -> x - 1"],
        "assets": [copy.deepcopy(p_entry)],
        "drivers": [],
        "overall": "pass",
        "extra_marker_field": {"nested": [1, 2, 3], "note": "kept verbatim"},
    }
    license_scan = {
        "component_id": "comp-foo",
        "gate_version": "license_scanner@4.0.3+9f2c41ab07de",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.55,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [
            {"reference_id": "ref-123", "license_family": "gpl-3.0",
             "risk_tier": "high", "score": 0.55}
        ],
        "notified": True,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    secret_scan = {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [
            {"rule_id": "AWS Access Key", "file": "verification/foo/test_x.py", "line": 3}
        ],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }

    manifest = {
        "spec_bundle_hash": H,
        "spec_bundle_parts": None,
        "model_pin": "claude-sonnet-5",
        "prompt_version": "v1",
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": 1, "tool_calls": 0,
                       "isolation": None},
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
        "assets": [copy.deepcopy(p_entry)],
        "drivers": [],
    }
    manifest_path = repo_root / "gen" / "foo" / ".provenance.json"
    _write(manifest_path, json.dumps(manifest, indent=2))

    committed = json.loads(manifest_path.read_text(encoding="utf-8"))

    result = provenance_checker.check_provenance("comp-foo", H, {}, repo_root)

    assert field(result, "hit") is True, (
        "expected hit, got reason " + repr(field(result, "reason"))
    )
    assert field(result, "reason") is None
    assert _as_plain(field(result, "verification_report")) == committed["verification_report"]
    assert _as_plain(field(result, "license_scan")) == committed["license_scan"]
    assert _as_plain(field(result, "secret_scan")) == committed["secret_scan"]