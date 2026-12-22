# hotdocs-criterion: sha256:1f27ebfe0cceaa5ff2d4c982b63974da07d3a0d5278b795876aa7b1fc6d30a10
"""AC-PROV-009: with provenance_hit true, write_provenance writes the
verification_report / license_scan / secret_scan it is handed verbatim,
and performs no lookup of its own (R-PROV-009)."""

import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-hitfoo"
SLUG = "hitfoo"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _logger_source(log_path, module_label):
    return (
        "def _log(event):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(" + repr(module_label) + " + ':' + event + '\\n')\n"
        "\n"
        "_log('import')\n"
        "\n"
    )


def _install_fakes(repo_root, log_path):
    # verifier-orchestrator: verify(component_id, repo_root, judge=None, test_author=None)
    vo = _logger_source(log_path, "verifier_orchestrator") + (
        "GATE_VERSION = 'verifier-orchestrator@5.0.0'\n"
        "DEFAULT_TEST_TIMEOUT = 300.0\n"
        "\n"
        "def verify(component_id, repo_root, judge=None, test_author=None):\n"
        "    _log('verify')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criteria': [],\n"
        "        'requirement_results': {},\n"
        "        'interface_drift': False,\n"
        "        'interface_drift_findings': [],\n"
        "        'mutation_score': None,\n"
        "        'mutation_error': None,\n"
        "        'mutation_threshold': None,\n"
        "        'mutation_mutants': None,\n"
        "        'mutation_killed': None,\n"
        "        'mutation_survivors': [],\n"
        "        'assets': [],\n"
        "        'drivers': [],\n"
        "        'overall': 'fail',\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "verifier-orchestrator" / "verifier_orchestrator.py", vo)

    # license-scanner: scan(component_id, repo_root), gate_version(repo_root)
    ls = _logger_source(log_path, "license_scanner") + (
        "def gate_version(repo_root):\n"
        "    _log('gate_version')\n"
        "    return 'license_scanner@4.0.0-no-reference-corpus'\n"
        "\n"
        "def scan(component_id, repo_root):\n"
        "    _log('scan')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'gate_version': 'license_scanner@4.0.0-no-reference-corpus',\n"
        "        'evaluated': False,\n"
        "        'reason': 'no-reference-corpus',\n"
        "        'similarity_score': None,\n"
        "        'block_threshold': None,\n"
        "        'blocked': False,\n"
        "        'matches': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "license-scanner" / "license_scanner.py", ls)

    # secret-scanner: scan(repo_root), scan_files(paths, repo_root=None), gate_version, propose
    ss = _logger_source(log_path, "secret_scanner") + (
        "def _result(scope):\n"
        "    return {\n"
        "        'scope': scope,\n"
        "        'gate_version': 'secret_scanner@4.0.0+detect-secrets.1.5.0',\n"
        "        'flagged': False,\n"
        "        'matches': [],\n"
        "        'allowed': [],\n"
        "        'digests': [],\n"
        "        'unused_allowlist_entries': [],\n"
        "        'notified': False,\n"
        "        'notification_delivery_error': None,\n"
        "        'cache_hit': False,\n"
        "    }\n"
        "\n"
        "def scan(repo_root):\n"
        "    _log('scan')\n"
        "    return _result('full')\n"
        "\n"
        "def scan_files(paths, repo_root=None):\n"
        "    _log('scan_files')\n"
        "    return _result('precommit')\n"
        "\n"
        "def gate_version(repo_root):\n"
        "    _log('gate_version')\n"
        "    return 'secret_scanner@4.0.0+detect-secrets.1.5.0'\n"
        "\n"
        "def propose(repo_root):\n"
        "    _log('propose')\n"
        "    return {'allowlist': {'version': 1, 'entries': []}, 'ineligible': []}\n"
    )
    _write(repo_root / "gen" / "secret-scanner" / "secret_scanner.py", ss)

    # cache-manager: get / put / CacheKey / CachedResult / Miss
    cm = _logger_source(log_path, "cache_manager") + (
        "from dataclasses import dataclass\n"
        "from typing import Any\n"
        "\n"
        "@dataclass\n"
        "class CacheKey:\n"
        "    spec_bundle_hash: Any = None\n"
        "    gate_inputs_hash: Any = None\n"
        "    gate_version: Any = None\n"
        "    model_pin: Any = None\n"
        "\n"
        "@dataclass\n"
        "class CachedResult:\n"
        "    gate_type: Any = None\n"
        "    payload: Any = None\n"
        "    stored_at: Any = None\n"
        "\n"
        "class Miss:\n"
        "    def __eq__(self, other):\n"
        "        return isinstance(other, Miss)\n"
        "    def __hash__(self):\n"
        "        return 0\n"
        "\n"
        "class SchemaValidationError(ValueError):\n"
        "    pass\n"
        "\n"
        "def get(cache_key, *, repo_root=None):\n"
        "    _log('get')\n"
        "    return Miss()\n"
        "\n"
        "def put(cache_key, result, *, repo_root=None):\n"
        "    _log('put')\n"
        "    return None\n"
        "\n"
        "def now_iso():\n"
        "    _log('now_iso')\n"
        "    return '2026-01-01T00:00:00Z'\n"
        "\n"
        "def stats(*, repo_root=None):\n"
        "    _log('stats')\n"
        "    return {'entry_count': 0}\n"
    )
    _write(repo_root / "gen" / "cache-manager" / "cache_manager.py", cm)


def _decoy_manifest():
    # A different, "prior" manifest sitting where a lookup might find it.
    return {
        "spec_bundle_hash": "sha256:" + "d" * 64,
        "spec_bundle_parts": None,
        "model_pin": "decoy-model",
        "prompt_version": "decoy",
        "retry_feedback": None,
        "generation": {"mode": "single", "generator_version": None,
                       "transcript_sha256": None, "turns": None,
                       "tool_calls": None, "isolation": None},
        "attempts": 9,
        "attempt_history": [],
        "pipeline_version": "v1",
        "gate_versions": {"decoy": "0"},
        "provenance_hit": False,
        "generated_at": "2020-01-01T00:00:00Z",
        "verification_run_id": SLUG + "-attempt-9",
        "verification_report": {"component_id": COMPONENT_ID, "overall": "DECOY-REPORT",
                                "criteria": [], "assets": [], "drivers": []},
        "license_scan": {"component_id": COMPONENT_ID, "marker": "DECOY-LICENSE"},
        "secret_scan": {"scope": "full", "marker": "DECOY-SECRET"},
        "assets": [],
        "drivers": [],
        "code_files": {},
    }


def test_ac_prov_009_provenance_hit_fields_written_verbatim_without_lookup(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "fake-calls.log"

    _install_fakes(repo_root, log_path)

    decoy_text = json.dumps(_decoy_manifest(), indent=2)
    gen_manifest = repo_root / "gen" / SLUG / ".provenance.json"
    ver_manifest = repo_root / "verification" / SLUG / ".provenance.json"
    _write(gen_manifest, decoy_text)
    _write(ver_manifest, decoy_text)

    verification_report = {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-HITFOO-001", "covers": "R-HITFOO-001", "kind": "compiled",
             "result": "pass"},
            {"id": "AC-HITFOO-002", "covers": "R-HITFOO-002", "kind": "llm-judge",
             "result": "skipped", "rationale": None},
        ],
        "requirement_results": {"R-HITFOO-001": "pass", "R-HITFOO-002": "skipped"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 0.875,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 8,
        "mutation_killed": 7,
        "mutation_survivors": ["hitfoo.py:3: a < b -> a >= b"],
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "a" * 64,
                    "versions": {"python": "3.14.0"}, "lockfile_sha256": None}],
        "drivers": [],
        "overall": "pass",
        "prior_marker": "FROM-PRIOR-MANIFEST-REPORT",
    }
    license_scan_result = {
        "component_id": COMPONENT_ID,
        "gate_version": "license_scanner@4.0.7+0123456789ab",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.125,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": True,
        "prior_marker": "FROM-PRIOR-MANIFEST-LICENSE",
    }
    secret_scan_result = {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [{"rule_id": "AWS Access Key", "file": "verification/hitfoo/t.py",
                     "line": 3}],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": True,
        "prior_marker": "FROM-PRIOR-MANIFEST-SECRET",
    }

    expected_report = copy.deepcopy(verification_report)
    expected_license = copy.deepcopy(license_scan_result)
    expected_secret = copy.deepcopy(secret_scan_result)

    inputs = {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "b" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": False,
            "files": {"hitfoo.py": "x = 1\n"},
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
        "gate_versions": {"compiler": "1.0.0",
                          "license_scanner": "license_scanner@4.0.7+0123456789ab"},
        "spec_bundle_parts": {"spec": "sha256:" + "c" * 64,
                              "dependency_code": "sha256:" + "e" * 64},
    }

    result = provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)
    assert result is None

    gen_bytes = gen_manifest.read_bytes()
    ver_bytes = ver_manifest.read_bytes()
    assert gen_bytes == ver_bytes

    for raw in (gen_bytes, ver_bytes):
        manifest = json.loads(raw.decode("utf-8"))
        assert field(manifest, "provenance_hit") is True
        assert field(manifest, "verification_report") == expected_report
        assert field(manifest, "license_scan") == expected_license
        assert field(manifest, "secret_scan") == expected_secret
        # Nothing from the decoy prior manifest leaked in.
        assert "DECOY" not in json.dumps(field(manifest, "verification_report"))
        assert "DECOY" not in json.dumps(field(manifest, "license_scan"))
        assert "DECOY" not in json.dumps(field(manifest, "secret_scan"))

    # The inputs themselves were not altered.
    assert verification_report == expected_report
    assert license_scan_result == expected_license
    assert secret_scan_result == expected_secret

    # No dependency was loaded or called by this component itself.
    calls = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert calls == ""