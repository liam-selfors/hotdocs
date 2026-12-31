# hotdocs-criterion: sha256:48e81dd81f23d3956b299316ce0dfc4f87a6d2bbbc477a7a30797881c1478fb6
"""AC-PROV-009: with provenance_hit true, write_provenance writes the
verification_report / license_scan / secret_scan its inputs carry,
verbatim and unchanged, and looks nothing up itself (R-PROV-009)."""

import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-provhit-sample"
SLUG = "provhit-sample"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _hash(ch):
    return "sha256:" + ch * 64


def _write_tripwire(repo_root, slug, module_name, log_path):
    """A module that records it was loaded at all: this component must
    never load any of these to source the three fields itself."""
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "from pathlib import Path as _P\n"
        "with open(" + repr(str(log_path)) + ", 'a') as _f:\n"
        "    _f.write(" + repr(module_name + " loaded") + " + '\\n')\n"
    )
    (d / (module_name + ".py")).write_text(src, encoding="utf-8")


def _verification_report():
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-PROVHIT-001", "covers": "R-PROVHIT-001",
             "kind": "compiled", "result": "pass"},
            {"id": "AC-PROVHIT-002", "covers": "R-PROVHIT-002",
             "kind": "llm-judge", "result": "skipped", "rationale": None},
        ],
        "requirement_results": {"R-PROVHIT-001": "pass",
                                "R-PROVHIT-002": "fail"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.875,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 8,
        "mutation_killed": 7,
        "mutation_survivors": ["provhit_sample.py:3: a < b -> a >= b"],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": _hash("a"),
                    "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
        "drivers": [],
        "containment": "contained by prior-run-marker-vr",
        "overall": "pass",
    }


def _license_scan():
    return {
        "component_id": COMPONENT_ID,
        "gate_version": "license_scanner@4.0.7+" + "b" * 12,
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.125,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [{"reference_id": "ref-prior-777",
                     "license_family": "mit", "risk_tier": "low",
                     "score": 0.125}],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": True,
    }


def _secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [{"rule_id": "Prior Marker Rule",
                     "file": "verification/provhit-sample/t.py", "line": 9}],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": True,
    }


def _prior_manifest():
    """A different, decoy manifest already on disk for this component:
    if the writer looked anything up, it would find these values."""
    return {
        "spec_bundle_hash": _hash("c"),
        "spec_bundle_parts": None,
        "model_pin": "decoy-model",
        "prompt_version": "v0",
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": None,
                       "tool_calls": None, "isolation": None},
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {},
        "provenance_hit": False,
        "generated_at": "2020-01-01T00:00:00Z",
        "verification_run_id": SLUG + "-attempt-1",
        "verification_report": {"overall": "fail", "decoy": "DECOY-VR",
                                "criteria": [], "assets": [], "drivers": []},
        "license_scan": {"decoy": "DECOY-LICENSE", "blocked": True},
        "secret_scan": {"decoy": "DECOY-SECRET", "flagged": True},
        "assets": [],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
        "indirect_code": None,
        "testing_hash": None,
    }


def test_ac_prov_009_provenance_hit_fields_written_verbatim(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "lookups.log"

    # Tripwires: any component this writer might use to source the fields.
    _write_tripwire(repo_root, "provenance-checker", "provenance_checker", log_path)
    _write_tripwire(repo_root, "verifier-orchestrator", "verifier_orchestrator", log_path)
    _write_tripwire(repo_root, "license-scanner", "license_scanner", log_path)
    _write_tripwire(repo_root, "secret-scanner", "secret_scanner", log_path)
    _write_tripwire(repo_root, "cache-manager", "cache_manager", log_path)

    # Decoy prior manifests at both locations.
    for top in ("gen", "verification"):
        d = repo_root / top / SLUG
        d.mkdir(parents=True, exist_ok=True)
        (d / ".provenance.json").write_text(
            json.dumps(_prior_manifest(), indent=2), encoding="utf-8")

    verification_report = _verification_report()
    license_scan = _license_scan()
    secret_scan = _secret_scan()

    inputs = {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": _hash("d"),
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"provhit_sample.py": "X = 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": verification_report,
        "license_scan_result": license_scan,
        "secret_scan_result": secret_scan,
        "provenance_hit": True,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {"compiler": "1.0.0"},
    }

    expected_vr = copy.deepcopy(verification_report)
    expected_ls = copy.deepcopy(license_scan)
    expected_ss = copy.deepcopy(secret_scan)

    result = provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)
    assert result is None

    # The inputs themselves were not altered.
    assert verification_report == expected_vr
    assert license_scan == expected_ls
    assert secret_scan == expected_ss

    gen_path = repo_root / "gen" / SLUG / ".provenance.json"
    ver_path = repo_root / "verification" / SLUG / ".provenance.json"
    assert gen_path.is_file()
    assert ver_path.is_file()
    assert gen_path.read_bytes() == ver_path.read_bytes()

    for path in (gen_path, ver_path):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert field(manifest, "provenance_hit") is True
        assert field(manifest, "verification_report") == expected_vr
        assert field(manifest, "license_scan") == expected_ls
        assert field(manifest, "secret_scan") == expected_ss
        text = path.read_text(encoding="utf-8")
        assert "DECOY" not in text

    # No lookup: nothing that could source these fields was ever loaded.
    logged = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert logged == ""