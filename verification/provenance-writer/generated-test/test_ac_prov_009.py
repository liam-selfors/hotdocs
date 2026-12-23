# hotdocs-criterion: sha256:cfeeff645478deeed90e8e1230509c39667bf57cc052e33053e8ea91b270851b
import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-widget"
SLUG = "widget"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write_fake_dependency(repo_root, slug, log_path):
    module_name = slug.replace("-", "_")
    directory = repo_root / "gen" / slug
    directory.mkdir(parents=True, exist_ok=True)
    source = (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "MODULE_TAG = " + repr(module_name) + "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write(line + '\\n')\n"
        "\n"
        "_log('import ' + MODULE_TAG)\n"
        "\n"
        "def __getattr__(name):\n"
        "    _log('getattr ' + MODULE_TAG + '.' + name)\n"
        "    raise AttributeError(name)\n"
    )
    (directory / (module_name + ".py")).write_text(source, encoding="utf-8")


def _prior_manifest():
    return {
        "spec_bundle_hash": "sha256:" + "9" * 64,
        "spec_bundle_parts": None,
        "model_pin": "prior-model",
        "prompt_version": "v0",
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": None,
                       "tool_calls": None, "isolation": None},
        "attempts": 1,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {"compiler": "0.0.1"},
        "provenance_hit": False,
        "generated_at": "2020-01-01T00:00:00Z",
        "verification_run_id": "widget-attempt-1",
        "verification_report": {"component_id": COMPONENT_ID,
                                "overall": "fail", "criteria": [],
                                "marker": "PRIOR-REPORT"},
        "license_scan": {"component_id": COMPONENT_ID, "marker": "PRIOR-LICENSE"},
        "secret_scan": {"scope": "full", "marker": "PRIOR-SECRET"},
        "assets": [],
        "drivers": [],
        "code_files": {},
        "depends_on": [],
    }


def test_ac_prov_009_provenance_hit_fields_written_verbatim_without_lookup(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    # Any dependency this component might use to look something up itself
    # is faked so that loading or touching it leaves a trace.
    for slug in ("provenance-checker", "verifier-orchestrator",
                 "license-scanner", "secret-scanner", "cache-manager"):
        _write_fake_dependency(repo_root, slug, log_path)

    # A prior manifest with different content sits where a lookup would find it.
    prior_text = json.dumps(_prior_manifest(), indent=2)
    for where in ("gen", "verification"):
        directory = repo_root / where / SLUG
        directory.mkdir(parents=True, exist_ok=True)
        (directory / ".provenance.json").write_text(prior_text, encoding="utf-8")

    verification_report = {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-WIDGET-001", "covers": "R-WIDGET-001",
             "kind": "compiled", "result": "pass"},
            {"id": "AC-WIDGET-002", "covers": "R-WIDGET-002",
             "kind": "llm-judge", "result": "skipped", "rationale": None},
        ],
        "requirement_results": {"R-WIDGET-001": "pass", "R-WIDGET-002": "skipped"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.875,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 8,
        "mutation_killed": 7,
        "mutation_survivors": ["widget.py:3: a < b -> a >= b"],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "b" * 64,
                    "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
        "drivers": [],
        "overall": "pass",
        "marker": "SOURCED-FROM-PRIOR-MANIFEST-REPORT",
    }
    license_scan_result = {
        "component_id": COMPONENT_ID,
        "gate_version": "license_scanner@4.0.3+" + "c" * 12,
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.25,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [{"reference_id": "ref-7", "license_family": "mit",
                     "risk_tier": "low", "score": 0.25}],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": True,
        "marker": "SOURCED-FROM-PRIOR-MANIFEST-LICENSE",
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
        "cache_hit": True,
        "marker": "SOURCED-FROM-PRIOR-MANIFEST-SECRET",
    }

    inputs = {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "a" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": True,
            "files": {"widget.py": "x = 1\n"},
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
        "license_scan_result": license_scan_result,
        "secret_scan_result": secret_scan_result,
        "provenance_hit": True,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {"compiler": "1.0.0", "license_scanner": "k-gram@1.0.0"},
        "spec_bundle_parts": {"spec": "sha256:" + "d" * 64,
                              "dependency_code": "sha256:" + "e" * 64},
    }

    expected_report = copy.deepcopy(verification_report)
    expected_license = copy.deepcopy(license_scan_result)
    expected_secret = copy.deepcopy(secret_scan_result)

    result = provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)
    assert result is None

    gen_manifest_path = repo_root / "gen" / SLUG / ".provenance.json"
    ver_manifest_path = repo_root / "verification" / SLUG / ".provenance.json"
    assert gen_manifest_path.is_file()
    assert ver_manifest_path.is_file()

    for manifest_path in (gen_manifest_path, ver_manifest_path):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["provenance_hit"] is True
        assert manifest["verification_report"] == expected_report
        assert manifest["license_scan"] == expected_license
        assert manifest["secret_scan"] == expected_secret
        # Nothing from the prior manifest leaked in.
        assert "PRIOR-REPORT" not in json.dumps(manifest)
        assert "PRIOR-LICENSE" not in json.dumps(manifest)
        assert "PRIOR-SECRET" not in json.dumps(manifest)

    assert gen_manifest_path.read_bytes() == ver_manifest_path.read_bytes()

    # The inputs handed in were not altered.
    assert verification_report == expected_report
    assert license_scan_result == expected_license
    assert secret_scan_result == expected_secret

    # No lookup was performed by this component: no dependency was loaded or touched.
    log_text = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert log_text == ""