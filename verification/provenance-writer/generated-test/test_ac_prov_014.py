# hotdocs-criterion: sha256:40ff4e6b1562745d8b35f016d8cedc91d13c03d771dcf53dfd193e1e9b25317e
import copy
import json
import re
from pathlib import Path

import provenance_writer


def _hash(ch):
    return "sha256:" + ch * 64


def _values():
    return {
        "component_id": "comp-foo",
        "generation_result": {
            "component_id": "comp-foo",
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
        },
        "verification_report": {
            "component_id": "comp-foo",
            "criteria": [
                {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
            ],
            "requirement_results": {"R-FOO-001": "pass"},
            "interface_drift": False,
            "interface_drift_findings": [],
            "mutation_score": 0.9,
            "mutation_error": None,
            "mutation_threshold": 0.8,
            "mutation_mutants": 10,
            "mutation_killed": 9,
            "mutation_survivors": ["foo.py:2: 1 -> 2"],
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
            "containment": "contained by sandbox-exec",
            "overall": "pass",
        },
        "license_scan_result": {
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
        },
        "secret_scan_result": {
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
        },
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
        "indirect_code": {"ledger-modeler": _hash("e")},
        "testing_hash": _hash("f"),
    }


def _read_manifest(repo_root):
    gen_path = Path(repo_root) / "gen" / "foo" / ".provenance.json"
    ver_path = Path(repo_root) / "verification" / "foo" / ".provenance.json"
    assert gen_path.is_file()
    assert ver_path.is_file()
    assert gen_path.read_bytes() == ver_path.read_bytes()
    manifest = json.loads(gen_path.read_text(encoding="utf-8"))
    assert isinstance(manifest, dict)
    return manifest


_TS = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


def test_dict_inputs_write_same_manifest_as_instance(tmp_path):
    dict_root = tmp_path / "dict_root"
    inst_root = tmp_path / "inst_root"
    dict_root.mkdir()
    inst_root.mkdir()

    dict_inputs = _values()
    assert isinstance(dict_inputs, dict)
    provenance_writer.write_provenance("comp-foo", dict_inputs, dict_root)

    instance = provenance_writer.ProvenanceInputs(**_values())
    assert not isinstance(instance, dict)
    provenance_writer.write_provenance("comp-foo", instance, inst_root)

    from_dict = _read_manifest(dict_root)
    from_inst = _read_manifest(inst_root)

    assert _TS.match(from_dict["generated_at"])
    assert _TS.match(from_inst["generated_at"])

    assert set(from_dict.keys()) == set(from_inst.keys())
    for key in from_inst:
        if key == "generated_at":
            continue
        assert from_dict[key] == from_inst[key], key

    # Values read from the dict-shaped inputs actually reached the manifest.
    expected = _values()
    assert from_dict["attempts"] == 2
    assert from_dict["provenance_hit"] is False
    assert from_dict["gate_versions"] == expected["gate_versions"]
    assert from_dict["license_scan"] == expected["license_scan_result"]
    assert from_dict["secret_scan"] == expected["secret_scan_result"]
    assert from_dict["verification_report"] == expected["verification_report"]
    assert from_dict["verification_run_id"] == "foo-attempt-2"


def test_instance_inputs_write_manifest(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    instance = provenance_writer.ProvenanceInputs(**_values())
    provenance_writer.write_provenance("comp-foo", instance, repo_root)
    manifest = _read_manifest(repo_root)
    assert manifest["attempts"] == 2
    assert manifest["verification_run_id"] == "foo-attempt-2"
    assert _TS.match(manifest["generated_at"])