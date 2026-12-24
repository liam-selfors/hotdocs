# hotdocs-criterion: sha256:bf798356c29cc9d2ae4cfccfb25251248bc11d139280457af709592b1c09fd86
"""AC-PROV-014: write_provenance accepts ProvenanceInputs as a plain dict
or as a ProvenanceInputs instance, reading every top-level field with dual
dict-or-attribute access (R-PROV-014)."""

import json
import re
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"

TIMESTAMP_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def _hash(ch):
    return "sha256:" + ch * 64


def _values():
    """Every ProvenanceInputs field, each a real-shaped value."""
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
    attempt_history = [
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
        "gate_versions": {
            "compiler": "1.0.0",
            "license_scanner": "license_scanner@4.0.0-no-reference-corpus",
        },
        "spec_bundle_parts": {"spec": _hash("c"), "dependency_code": _hash("d")},
    }


def _read_manifest(repo_root):
    # Exact paths, never a glob: .provenance.json is a hidden file.
    gen_path = repo_root / "gen" / SLUG / ".provenance.json"
    ver_path = repo_root / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file(), "no manifest at " + str(gen_path)
    assert ver_path.is_file(), "no manifest at " + str(ver_path)
    manifest = json.loads(gen_path.read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    return manifest


def test_dict_inputs_write_same_manifest_as_instance(tmp_path):
    root_dict = tmp_path / "from-dict"
    root_inst = tmp_path / "from-instance"
    root_dict.mkdir()
    root_inst.mkdir()

    dict_inputs = _values()
    assert isinstance(dict_inputs, dict)
    assert not isinstance(dict_inputs, provenance_writer.ProvenanceInputs)

    provenance_writer.write_provenance(COMPONENT_ID, dict_inputs, root_dict)

    instance_inputs = provenance_writer.ProvenanceInputs(**_values())
    provenance_writer.write_provenance(COMPONENT_ID, instance_inputs, root_inst)

    from_dict = _read_manifest(root_dict)
    from_inst = _read_manifest(root_inst)

    # generated_at is the wall-clock write time of each call, so it may
    # differ by a second between two writes; both must still be well-formed.
    assert TIMESTAMP_RE.match(from_dict["generated_at"])
    assert TIMESTAMP_RE.match(from_inst["generated_at"])

    assert set(from_dict.keys()) == set(from_inst.keys())
    for key in from_inst:
        if key == "generated_at":
            continue
        assert from_dict[key] == from_inst[key], (
            "field " + repr(key) + " differs: dict gave " + repr(from_dict[key])
            + ", instance gave " + repr(from_inst[key])
        )

    # The dict's top-level fields were actually read, not defaulted.
    assert from_dict["attempts"] == 2
    assert from_dict["provenance_hit"] is False
    assert from_dict["gate_versions"] == dict_inputs["gate_versions"]
    assert from_dict["verification_report"] is not None
    assert from_dict["verification_report"]["overall"] == "pass"
    assert from_dict["license_scan"]["reason"] == "no-reference-corpus"
    assert from_dict["secret_scan"]["scope"] == "full"
    assert from_dict["model_pin"] == "claude-sonnet-5"
    assert from_dict["spec_bundle_hash"] == _hash("a")
    assert from_dict["verification_run_id"] == SLUG + "-attempt-2"


def test_instance_inputs_write_manifest(tmp_path):
    instance_inputs = provenance_writer.ProvenanceInputs(**_values())
    assert not isinstance(instance_inputs, dict)

    provenance_writer.write_provenance(COMPONENT_ID, instance_inputs, tmp_path)

    manifest = _read_manifest(tmp_path)
    assert manifest["attempts"] == 2
    assert manifest["verification_run_id"] == SLUG + "-attempt-2"