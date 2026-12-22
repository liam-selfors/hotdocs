# hotdocs-criterion: sha256:fc9e3ca88410d12ec719ee9231fa78189157356e6c569cadd842fadd024717bc
import copy
import dataclasses
import json
import re
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-foo"
SLUG = "foo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _values():
    generation_result = {
        "component_id": COMPONENT_ID,
        "spec_bundle_hash": "sha256:" + "1" * 64,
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
                "adapter_sha256": "sha256:" + "2" * 64,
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
        "spec_bundle_parts": {
            "spec": "sha256:" + "3" * 64,
            "dependency_code": "sha256:" + "4" * 64,
        },
    }


def _make_instance(values):
    cls = provenance_writer.ProvenanceInputs
    kwargs = copy.deepcopy(values)
    if dataclasses.is_dataclass(cls):
        names = {f.name for f in dataclasses.fields(cls)}
        kwargs = {k: v for k, v in kwargs.items() if k in names}
    instance = cls(**kwargs)
    assert not isinstance(instance, dict)
    return instance


def _make_repo(root):
    root.mkdir(parents=True, exist_ok=True)
    code_dir = root / "gen" / SLUG
    code_dir.mkdir(parents=True, exist_ok=True)
    (code_dir / "foo.py").write_text("def run():\n    return 1\n", encoding="utf-8")
    return root


def _read_manifests(repo_root):
    gen_path = repo_root / "gen" / SLUG / ".provenance.json"
    ver_path = repo_root / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file()
    assert ver_path.is_file()
    assert gen_path.read_bytes() == ver_path.read_bytes()
    return json.loads(gen_path.read_text(encoding="utf-8"))


def _check_written_at(manifest):
    assert re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
        manifest["generated_at"],
    )


def test_dict_inputs_write_manifest_identical_to_instance_inputs(tmp_path):
    values = _values()

    dict_root = _make_repo(tmp_path / "dict_repo")
    dict_inputs = copy.deepcopy(values)
    assert isinstance(dict_inputs, dict)
    provenance_writer.write_provenance(COMPONENT_ID, dict_inputs, dict_root)
    dict_manifest = _read_manifests(dict_root)

    inst_root = _make_repo(tmp_path / "inst_repo")
    instance = _make_instance(values)
    provenance_writer.write_provenance(COMPONENT_ID, instance, inst_root)
    inst_manifest = _read_manifests(inst_root)

    _check_written_at(dict_manifest)
    _check_written_at(inst_manifest)

    assert list(dict_manifest.keys()) == list(inst_manifest.keys())
    for key in dict_manifest:
        if key == "generated_at":
            continue
        assert dict_manifest[key] == inst_manifest[key], key

    # The dict-shaped inputs were really read, not defaulted.
    assert dict_manifest["attempts"] == 2
    assert dict_manifest["provenance_hit"] is False
    assert dict_manifest["gate_versions"] == values["gate_versions"]
    assert dict_manifest["license_scan"] == values["license_scan_result"]
    assert dict_manifest["secret_scan"] == values["secret_scan_result"]
    assert dict_manifest["verification_report"] == values["verification_report"]
    assert dict_manifest["assets"] == values["verification_report"]["assets"]
    assert dict_manifest["model_pin"] == "claude-sonnet-5"
    assert dict_manifest["verification_run_id"] == "foo-attempt-2"


def test_instance_inputs_write_manifest(tmp_path):
    values = _values()
    repo_root = _make_repo(tmp_path / "repo")
    instance = _make_instance(values)

    provenance_writer.write_provenance(COMPONENT_ID, instance, repo_root)

    manifest = _read_manifests(repo_root)
    _check_written_at(manifest)
    assert manifest["attempts"] == 2
    assert manifest["provenance_hit"] is False
    assert manifest["gate_versions"] == values["gate_versions"]
    assert manifest["license_scan"] == values["license_scan_result"]
    assert manifest["secret_scan"] == values["secret_scan_result"]
    assert manifest["verification_run_id"] == "foo-attempt-2"