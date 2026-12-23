# hotdocs-criterion: sha256:001c64d3cda494b454b641cdcefcdd4e61c5b2c45aa0ec217de9bd664796ea00
import copy
import json
import re
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _hash(ch):
    return "sha256:" + ch * 64


def _values():
    generation_result = {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": _hash("a"),
        "model": "claude-sonnet-5",
        "prompt_version": "v12",
        "cache_hit": False,
        "files": {"foo.py": "def run():\n    return 1\n"},
        "model_call_error": None,
        "refused": None,
        "retry_feedback": ["R-FOO-003"],
        "mode": "single",
        "transcript_sha256": None,
        "turns": 1,
        "tool_calls": 0,
        "isolation": None,
    }
    verification_report = {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.92,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 25,
        "mutation_killed": 23,
        "mutation_survivors": [],
        "assets": [
            {
                "kind": "python",
                "path": ".",
                "definition_sha256": None,
                "adapter_sha256": _hash("b"),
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
        "component_id": COMPONENT_ID,
        "generation_result": generation_result,
        "verification_report": verification_report,
        "license_scan_result": license_scan_result,
        "secret_scan_result": secret_scan_result,
        "provenance_hit": False,
        "attempts": 2,
        "attempt_history": [
            {
                "number": 1,
                "outcome": "verification_failed",
                "retry_feedback": [],
                "error_category": None,
                "failed_requirements": ["R-FOO-003"],
                "transcript_sha256": None,
            },
            {
                "number": 2,
                "outcome": "passed",
                "retry_feedback": ["R-FOO-003"],
                "error_category": None,
                "failed_requirements": [],
                "transcript_sha256": None,
            },
        ],
        "gate_versions": {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {"spec": _hash("c"), "dependency_code": _hash("d")},
    }


def _read_manifest(repo_root):
    gen_path = repo_root / "gen" / SLUG / ".provenance.json"
    ver_path = repo_root / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file(), "manifest missing at " + str(gen_path)
    assert ver_path.is_file(), "manifest missing at " + str(ver_path)
    gen_bytes = gen_path.read_bytes()
    assert gen_bytes == ver_path.read_bytes()
    manifest = json.loads(gen_bytes.decode("utf-8"))
    assert isinstance(manifest, dict)
    return manifest


GENERATED_AT = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def test_dict_inputs_write_same_manifest_as_instance(tmp_path):
    dict_root = tmp_path / "dict_root"
    inst_root = tmp_path / "inst_root"
    dict_root.mkdir()
    inst_root.mkdir()

    dict_inputs = copy.deepcopy(_values())
    assert type(dict_inputs) is dict
    provenance_writer.write_provenance(COMPONENT_ID, dict_inputs, dict_root)
    dict_manifest = _read_manifest(dict_root)

    instance = provenance_writer.ProvenanceInputs(**copy.deepcopy(_values()))
    assert not isinstance(instance, dict)
    provenance_writer.write_provenance(COMPONENT_ID, instance, inst_root)
    inst_manifest = _read_manifest(inst_root)

    assert set(dict_manifest) == set(inst_manifest)
    for key in inst_manifest:
        if key == "generated_at":
            continue
        assert dict_manifest[key] == inst_manifest[key], key
    assert GENERATED_AT.match(dict_manifest["generated_at"])
    assert GENERATED_AT.match(inst_manifest["generated_at"])

    # The dict's top-level fields really were read, not defaulted.
    assert dict_manifest["provenance_hit"] is False
    assert dict_manifest["attempts"] == 2
    assert dict_manifest["gate_versions"] == {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"}
    assert dict_manifest["verification_run_id"] == "foo-attempt-2"
    assert dict_manifest["model_pin"] == "claude-sonnet-5"
    assert dict_manifest["spec_bundle_hash"] == _hash("a")
    assert dict_manifest["license_scan"] == _values()["license_scan_result"]
    assert dict_manifest["secret_scan"] == _values()["secret_scan_result"]
    assert dict_manifest["verification_report"] == _values()["verification_report"]
    assert dict_manifest["assets"] == _values()["verification_report"]["assets"]


def test_instance_inputs_write_manifest(tmp_path):
    instance = provenance_writer.ProvenanceInputs(**copy.deepcopy(_values()))
    assert not isinstance(instance, dict)
    provenance_writer.write_provenance(COMPONENT_ID, instance, tmp_path)
    manifest = _read_manifest(tmp_path)
    assert manifest["attempts"] == 2
    assert manifest["provenance_hit"] is False
    assert manifest["verification_run_id"] == "foo-attempt-2"
    assert manifest["gate_versions"] == {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"}