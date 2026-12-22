# hotdocs-criterion: sha256:2683d158eeef9b252e50955b81bd990441520abcb5789c42daa92407e0f4a4bf
"""AC-PACKET-005: compliance_flags is its own explicit section.

license_scan/secret_scan are always present (``[]`` when clean); the
secret_scan section reflects only VerifyReport.secret_scan (the one fresh
repository scan), never a component's stored secret_scan.
"""

import json
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _secret_scan_result(flagged, matches):
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": flagged,
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _license_scan_result(blocked):
    return {
        "blocked": blocked,
        "findings": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def _verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "llm-judge",
             "result": "pass", "rationale": "ok"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def _provenance_check_result(component_license_scan, component_secret_scan):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(),
        "license_scan": component_license_scan,
        "secret_scan": component_secret_scan,
        "environment_changes": [],
    }


def _verify_report(repo_secret_scan, component_license_scan, component_secret_scan):
    flagged = bool(repo_secret_scan and repo_secret_scan.get("flagged"))
    return {
        "scope": "blast-radius",
        "ready": not flagged,
        "components": {
            "comp-foo": _provenance_check_result(
                component_license_scan, component_secret_scan
            ),
        },
        "capabilities": {},
        "secret_scan": repo_secret_scan,
        "not_ready_reasons": (
            ["secret scan flagged: a/b.py:3 AWS Access Key"] if flagged else []
        ),
    }


def _build_repo(tmp_path, verify_report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker_calls.log"

    _write(
        repo_root / "specs" / "components" / "foo" / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — Foo MUST do its job.\n",
    )
    _write(
        repo_root / "specs" / "components" / "foo" / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: llm-judge\n"
        "\n"
        "Foo does its job.\n",
    )
    _write(repo_root / "legacy" / "foo" / "foo.py", "def foo():\n    return 1\n")

    tracker_src = (
        "import json\n"
        "\n"
        "_LOG_PATH = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(verify_report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(_LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return json.loads(json.dumps(_REPORT))\n"
        "\n"
        "\n"
        "def write_attempt_record(component_id, generation_result, verification_report,\n"
        "                         spec_bundle_hash, repo_root):\n"
        "    raise RuntimeError('write_attempt_record is not expected in this test')\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    _write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        tracker_src,
    )

    _git(repo_root, "init", "-q")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "fixture")
    return repo_root, log_path


def _compliance_flags(tmp_path, verify_report):
    repo_root, log_path = _build_repo(tmp_path, verify_report)
    packet = review_packet_builder.build_review_packet(
        ["comp-foo", "R-FOO-001"], repo_root
    )
    assert log_path.is_file(), "provenance-tracker stand-in was never called"
    assert "check_readiness" in log_path.read_text(encoding="utf-8")
    assert has_field(packet, "compliance_flags"), "compliance_flags omitted"
    flags = field(packet, "compliance_flags")
    assert flags is not None, "compliance_flags is null"
    return flags


def _normalize(value):
    return json.loads(json.dumps(value))


def test_clean_scans_give_explicit_empty_sections(tmp_path):
    report = _verify_report(
        repo_secret_scan=_secret_scan_result(False, []),
        component_license_scan=_license_scan_result(False),
        component_secret_scan=_secret_scan_result(False, []),
    )
    flags = _compliance_flags(tmp_path, report)

    assert has_field(flags, "license_scan"), "compliance_flags.license_scan omitted"
    assert has_field(flags, "secret_scan"), "compliance_flags.secret_scan omitted"
    license_scan = field(flags, "license_scan")
    secret_scan = field(flags, "secret_scan")
    assert license_scan is not None
    assert secret_scan is not None
    assert list(license_scan) == []
    assert list(secret_scan) == []


def test_component_stored_secret_scan_is_never_read(tmp_path):
    stored_flagged = _secret_scan_result(
        True,
        [{"rule_id": "AWS Access Key", "risk_tier": "high",
          "file": "legacy/foo/foo.py", "line": 1}],
    )
    report = _verify_report(
        repo_secret_scan=_secret_scan_result(False, []),
        component_license_scan=_license_scan_result(False),
        component_secret_scan=stored_flagged,
    )
    flags = _compliance_flags(tmp_path, report)

    assert has_field(flags, "secret_scan"), "compliance_flags.secret_scan omitted"
    secret_scan = field(flags, "secret_scan")
    assert secret_scan is not None
    assert list(secret_scan) == []


def test_flagged_repository_scan_is_one_entry_with_null_component(tmp_path):
    s = _secret_scan_result(
        True,
        [{"file": "a/b.py", "line": 3, "rule_id": "AWS Access Key",
          "risk_tier": "high"}],
    )
    report = _verify_report(
        repo_secret_scan=s,
        component_license_scan=_license_scan_result(False),
        component_secret_scan=_secret_scan_result(False, []),
    )
    flags = _compliance_flags(tmp_path, report)

    assert has_field(flags, "secret_scan"), "compliance_flags.secret_scan omitted"
    secret_scan = list(field(flags, "secret_scan"))
    assert len(secret_scan) == 1
    entry = secret_scan[0]
    if isinstance(entry, dict):
        assert set(entry.keys()) == {"component_id", "result"}
    assert field(entry, "component_id") is None
    assert _normalize(field(entry, "result")) == _normalize(s)
    assert _normalize([
        {"component_id": field(entry, "component_id"),
         "result": field(entry, "result")}
    ]) == _normalize([{"component_id": None, "result": s}])