# hotdocs-criterion: sha256:e6e944f18983fa599492f649bd9166607328e8af77d42dd55668a1603f08a9e3
"""AC-PROV-014: write_provenance reads every top-level field of `inputs`
with dual dict-or-attribute access, so a plain dict and a ProvenanceInputs
instance built from the same values yield the same manifest."""

import copy
import json
import re

import provenance_writer


COMPONENT_ID = "comp-prov-dual"
SLUG = "prov-dual"

GENERATED_AT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _values():
    generation_result = {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": "sha256:" + "1" * 64,
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"prov_dual.py": "def f():\n    return 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": ["R-PROV-003"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    verification_report = {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-PROV-001", "covers": "R-PROV-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-PROV-001": "pass"},
        "interface_drift": False,
        "mutation_score": 0.92,
        "mutation_error": None,
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": "sha256:" + "a" * 64,
                "versions": {"python": "3.12.4"},
                "lockfile_sha256": None,
            }
        ],
        "drivers": [],
        "overall": "pass",
    }
    license_scan_result = {
        "component_id": COMPONENT_ID,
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
    secret_scan_result = {
        "scope": "full",
        "gate_version": "secret_scanner@3.1.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }
    attempt_history = [
        {
            "number": 1,
            "outcome": "verification_failed",
            "retry_feedback": [],
            "error_category": None,
            "failed_requirements": ["R-PROV-003"],
            "transcript_sha256": None,
        },
        {
            "number": 2,
            "outcome": "passed",
            "retry_feedback": ["R-PROV-003"],
            "error_category": None,
            "failed_requirements": [],
            "transcript_sha256": None,
        },
    ]
    return {
        "component_id": COMPONENT_ID,
        "generation_result": generation_result,
        "verification_report": verification_report,
        "license_scan_result": license_scan_result,
        "secret_scan_result": secret_scan_result,
        "provenance_hit": False,
        "attempts": 2,
        "attempt_history": attempt_history,
        "gate_versions": {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {
            "spec": "sha256:" + "2" * 64,
            "dependency_code": "sha256:" + "3" * 64,
        },
    }


def _read_manifest(repo_root):
    gen_path = repo_root / "gen" / SLUG / ".provenance.json"
    ver_path = repo_root / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file(), "manifest missing at " + str(gen_path)
    assert ver_path.is_file(), "manifest missing at " + str(ver_path)
    gen_bytes = gen_path.read_bytes()
    assert gen_bytes == ver_path.read_bytes()
    return json.loads(gen_bytes.decode("utf-8"))


def _without_time(manifest):
    out = dict(manifest)
    assert GENERATED_AT_RE.match(out["generated_at"])
    del out["generated_at"]
    return out


def test_dict_inputs_match_instance_inputs(tmp_path):
    dict_root = tmp_path / "dict_root"
    inst_root = tmp_path / "inst_root"
    dict_root.mkdir()
    inst_root.mkdir()

    dict_inputs = copy.deepcopy(_values())
    assert isinstance(dict_inputs, dict)
    provenance_writer.write_provenance(COMPONENT_ID, dict_inputs, dict_root)
    dict_manifest = _read_manifest(dict_root)

    instance_inputs = provenance_writer.ProvenanceInputs(**copy.deepcopy(_values()))
    assert not isinstance(instance_inputs, dict)
    provenance_writer.write_provenance(COMPONENT_ID, instance_inputs, inst_root)
    inst_manifest = _read_manifest(inst_root)

    assert set(dict_manifest) == set(inst_manifest)
    assert _without_time(dict_manifest) == _without_time(inst_manifest)

    # The dict's top-level fields were actually read, not defaulted.
    assert dict_manifest["attempts"] == 2
    assert dict_manifest["provenance_hit"] is False
    assert dict_manifest["gate_versions"] == {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"}
    assert dict_manifest["verification_run_id"] == SLUG + "-attempt-2"
    assert dict_manifest["model_pin"] == "claude-sonnet-5"
    assert dict_manifest["license_scan"]["gate_version"] == "license_scanner@4.0.0-no-reference-corpus"
    assert dict_manifest["secret_scan"]["scope"] == "full"
    assert dict_manifest["verification_report"]["overall"] == "pass"
    assert dict_manifest["assets"] == _values()["verification_report"]["assets"]


def test_instance_inputs_write_without_raising(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    instance_inputs = provenance_writer.ProvenanceInputs(**copy.deepcopy(_values()))
    assert not isinstance(instance_inputs, dict)
    assert field(instance_inputs, "component_id") == COMPONENT_ID

    provenance_writer.write_provenance(COMPONENT_ID, instance_inputs, repo_root)

    manifest = _read_manifest(repo_root)
    assert manifest["attempts"] == 2
    assert manifest["verification_run_id"] == SLUG + "-attempt-2"
    assert GENERATED_AT_RE.match(manifest["generated_at"])