# hotdocs-criterion: sha256:a06832e95b9853c44b6b18558fc03a707d447f48ac3211157c4a4361331f5b77
"""AC-PROV-009: with provenance_hit true, write_provenance writes the
verification_report / license_scan / secret_scan it is handed verbatim,
and performs no lookup of its own (R-PROV-009)."""

import copy
import json
from pathlib import Path

import provenance_writer


COMPONENT_ID = "comp-prov-hit-sample"
SLUG = "prov-hit-sample"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _carried_verification_report():
    # Distinctive values, as if sourced by the caller from a prior manifest.
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-PRIOR-001", "covers": "R-PRIOR-001", "kind": "compiled",
             "result": "pass"},
            {"id": "AC-PRIOR-002", "covers": "R-PRIOR-002", "kind": "llm-judge",
             "result": "skipped", "rationale": "carried from prior manifest 7f3a"},
        ],
        "requirement_results": {"R-PRIOR-001": "pass", "R-PRIOR-002": "skipped"},
        "interface_drift": False,
        "mutation_score": 0.8125,
        "mutation_error": None,
        "assets": [{"kind": "python", "path": ".", "definition_sha256": None,
                    "adapter_sha256": "sha256:" + "a" * 64,
                    "versions": {"python": "3.12.4"},
                    "lockfile_sha256": None}],
        "drivers": [],
        "overall": "pass",
        "prior_marker": "verification-from-prior-manifest-91c2",
    }


def _carried_license_scan():
    return {
        "component_id": COMPONENT_ID,
        "gate_version": "license_scanner@4.0.7+abcdef012345",
        "evaluated": True,
        "reason": None,
        "similarity_score": 0.123,
        "block_threshold": 0.7,
        "blocked": False,
        "matches": [{"reference_id": "ref-prior-42", "license_family": "mit",
                     "risk_tier": "low", "score": 0.123}],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": True,
        "prior_marker": "license-from-prior-manifest-55aa",
    }


def _carried_secret_scan():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@3.1.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [{"rule_id": "AWS Access Key",
                     "file": "verification/prov-hit-sample/test_x.py", "line": 9}],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": True,
        "prior_marker": "secret-from-prior-manifest-0b0b",
    }


def _inputs():
    return {
        "component_id": COMPONENT_ID,
        "generation_result": {
            "component_id": COMPONENT_ID,
            "spec_bundle_hash": "sha256:" + "1" * 64,
            "model": "claude-sonnet-5",
            "prompt_version": "v12",
            "cache_hit": True,
            "files": {"prov_hit_sample.py": "X = 1\n"},
            "model_call_error": None,
            "refused": None,
            "retry_feedback": None,
            "mode": "single",
            "transcript_sha256": None,
            "turns": 1,
            "tool_calls": 0,
            "isolation": None,
        },
        "verification_report": _carried_verification_report(),
        "license_scan_result": _carried_license_scan(),
        "secret_scan_result": _carried_secret_scan(),
        "provenance_hit": True,
        "attempts": 1,
        "attempt_history": [],
        "gate_versions": {"compiler": "1.0.0"},
    }


def _write_stale_prior_manifest(path):
    stale = {
        "provenance_hit": False,
        "verification_report": {"overall": "fail", "prior_marker": "STALE-on-disk"},
        "license_scan": {"prior_marker": "STALE-on-disk"},
        "secret_scan": {"prior_marker": "STALE-on-disk"},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(stale), encoding="utf-8")


def _write_logging_fake_provenance_checker(repo_root, log_path):
    # A fake provenance-checker that records any import or use of itself.
    src = (
        "import pathlib\n"
        "_LOG = pathlib.Path(" + repr(str(log_path)) + ")\n"
        "def _log(line):\n"
        "    with _LOG.open('a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "_log('imported')\n"
        "def check(*args, **kwargs):\n"
        "    _log('check called')\n"
        "    raise RuntimeError('provenance-writer must not look anything up')\n"
        "def lookup(*args, **kwargs):\n"
        "    _log('lookup called')\n"
        "    raise RuntimeError('provenance-writer must not look anything up')\n"
        "def __getattr__(name):\n"
        "    _log('getattr ' + name)\n"
        "    raise AttributeError(name)\n"
    )
    d = repo_root / "gen" / "provenance-checker"
    d.mkdir(parents=True, exist_ok=True)
    (d / "provenance_checker.py").write_text(src, encoding="utf-8")


def test_ac_prov_009_hit_fields_written_verbatim_without_lookup(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "checker_calls.log"
    _write_logging_fake_provenance_checker(repo_root, log_path)

    gen_manifest = repo_root / "gen" / SLUG / ".provenance.json"
    ver_manifest = repo_root / "verification" / SLUG / ".provenance.json"
    # A prior manifest already sits on disk with different values; the
    # writer must not consult it.
    _write_stale_prior_manifest(gen_manifest)
    _write_stale_prior_manifest(ver_manifest)

    inputs = _inputs()
    inputs_before = copy.deepcopy(inputs)

    result = provenance_writer.write_provenance(COMPONENT_ID, inputs, repo_root)
    assert result is None

    # The inputs themselves are left unchanged.
    assert inputs == inputs_before

    gen_bytes = gen_manifest.read_bytes()
    ver_bytes = ver_manifest.read_bytes()
    assert gen_bytes == ver_bytes

    for raw in (gen_bytes, ver_bytes):
        manifest = json.loads(raw.decode("utf-8"))
        assert field(manifest, "provenance_hit") is True
        assert field(manifest, "verification_report") == _carried_verification_report()
        assert field(manifest, "license_scan") == _carried_license_scan()
        assert field(manifest, "secret_scan") == _carried_secret_scan()
        assert "STALE-on-disk" not in raw.decode("utf-8")

    # No lookup was performed by this component: the fake provenance-checker
    # was never imported or used.
    assert not log_path.exists() or log_path.read_text(encoding="utf-8") == ""