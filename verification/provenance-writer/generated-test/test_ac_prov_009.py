# hotdocs-criterion: sha256:e2eb6f04d5d649b2014f8b0638963c857aff0bf210355472f1060bf90cedc0e8
"""AC-PROV-009: with provenance_hit true, write_provenance writes the
verification_report / license_scan / secret_scan it was handed verbatim,
performing no lookup of its own (R-PROV-009)."""

import json
from pathlib import Path

import provenance_writer


SLUG = "provhitwidget"
COMPONENT_ID = "comp-" + SLUG


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _sourced_verification_report():
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-PROVHITWIDGET-001", "covers": "R-PROVHITWIDGET-001",
             "kind": "compiled", "result": "pass"},
            {"id": "AC-PROVHITWIDGET-002", "covers": "R-PROVHITWIDGET-002",
             "kind": "generated-test", "result": "pass",
             "test_authoring": {"model": "prior-model-x", "seed": 7,
                                "prompt_version": "v-prior", "cache_hit": True}},
        ],
        "requirement_results": {"R-PROVHITWIDGET-001": "pass",
                                "R-PROVHITWIDGET-002": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.875,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 8,
        "mutation_killed": 7,
        "mutation_survivors": ["provhitwidget.py:3: a < b -> a >= b"],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "b" * 64,
                    "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
        "drivers": [],
        "overall": "pass",
        "prior_marker": "sourced-from-prior-manifest-by-caller",
    }


def _sourced_license_scan():
    return {
        "component_id": COMPONENT_ID,
        "gate_version": "license_scanner@4.0.3+" + "c" * 12,
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.125,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [{"reference_id": "ref-prior-9", "license_family": "mit",
                     "risk_tier": "low", "score": 0.125}],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": True,
        "prior_marker": "license-from-prior",
    }


def _sourced_secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [{"rule_id": "Hex High Entropy String",
                     "file": "verification/provhitwidget/test_x.py", "line": 4}],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": True,
        "prior_marker": "secret-from-prior",
    }


def _write_lookup_trap(repo_root, slug, module_name, log_path):
    """A fake dependency that logs if it is ever loaded or called."""
    d = repo_root / "gen" / slug
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "def _log(what):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(what + '\\n')\n"
        "_log('loaded ' + " + repr(module_name) + ")\n"
        "def __getattr__(name):\n"
        "    _log('attr ' + name)\n"
        "    def _called(*args, **kwargs):\n"
        "        _log('called ' + name)\n"
        "        return None\n"
        "    return _called\n"
    )
    (d / (module_name + ".py")).write_text(src, encoding="utf-8")


def _write_stale_prior_manifest(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    stale = {
        "provenance_hit": False,
        "verification_report": {"overall": "fail", "prior_marker": "STALE-ON-DISK"},
        "license_scan": {"prior_marker": "STALE-ON-DISK"},
        "secret_scan": {"prior_marker": "STALE-ON-DISK"},
    }
    path.write_text(json.dumps(stale), encoding="utf-8")


def test_ac_prov_009_hit_fields_written_verbatim_without_lookup(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "lookup.log"

    # Any lookup this component made itself would go through these.
    _write_lookup_trap(repo_root, "provenance-checker", "provenance_checker", log_path)
    _write_lookup_trap(repo_root, "cache-manager", "cache_manager", log_path)
    _write_lookup_trap(repo_root, "verifier-orchestrator", "verifier_orchestrator", log_path)
    _write_lookup_trap(repo_root, "license-scanner", "license_scanner", log_path)
    _write_lookup_trap(repo_root, "secret-scanner", "secret_scanner", log_path)

    gen_manifest = repo_root / "gen" / SLUG / ".provenance.json"
    ver_manifest = repo_root / "verification" / SLUG / ".provenance.json"
    # A different, stale prior manifest sits where a lookup could find it.
    _write_stale_prior_manifest(gen_manifest)
    _write_stale_prior_manifest(ver_manifest)

    report = _sourced_verification_report()
    license_scan = _sourced_license_scan()
    secret_scan = _sourced_secret_scan()
    expected_report = json.loads(json.dumps(report))
    expected_license = json.loads(json.dumps(license_scan))
    expected_secret = json.loads(json.dumps(secret_scan))

    inputs = {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "a" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"provhitwidget.py": "def f():\n    return 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": report,
        "license_scan_result": license_scan,
        "secret_scan_result": secret_scan,
        "provenance_hit": True,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {"compiler": "1.0.0"},
        "spec_bundle_parts": {"spec": "sha256:" + "d" * 64,
                              "dependency_code": "sha256:" + "e" * 64},
    }

    result = provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)
    assert result is None

    assert gen_manifest.is_file()
    assert ver_manifest.is_file()
    gen_bytes = gen_manifest.read_bytes()
    assert gen_bytes == ver_manifest.read_bytes()

    manifest = json.loads(gen_bytes.decode("utf-8"))
    assert manifest["provenance_hit"] is True
    assert manifest["verification_report"] == expected_report
    assert manifest["license_scan"] == expected_license
    assert manifest["secret_scan"] == expected_secret
    assert "STALE-ON-DISK" not in gen_bytes.decode("utf-8")

    # The inputs themselves were not altered.
    assert report == expected_report
    assert license_scan == expected_license
    assert secret_scan == expected_secret

    # No lookup: none of the trap dependencies was loaded or called.
    logged = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert logged == ""