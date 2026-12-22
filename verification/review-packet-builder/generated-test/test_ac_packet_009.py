# hotdocs-criterion: sha256:34c0177b26c857b92ef07f7bcde0e89518562e3386a087a1a187427d0f63960d
"""AC-PACKET-009: a review packet is always produced (R-PACKET-009).

Covers three situations:
1. A fully clean merge (no flags, no warnings, every provenance hit).
2. A freshly git-init'd repo with zero commits (no HEAD).
3. A repo_root that is not a git repository at all, with a flagged
   top-level secret scan reported by provenance-tracker.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


COMPONENT_ID = "comp-foo"
CHANGED_IDS = ["comp-foo", "R-FOO-002"]


def _verification_report():
    return {
        "component_id": COMPONENT_ID,
        "criteria": [
            {"id": "AC-FOO-002", "covers": "R-FOO-002", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-002": "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": 1.0,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def _license_scan():
    return {"blocked": False, "flagged": False, "findings": []}


def _secret_scan(flagged, matches):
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


def _verify_report(top_secret_scan):
    flagged = bool(top_secret_scan is not None and top_secret_scan["flagged"])
    return {
        "scope": "blast-radius",
        "ready": not flagged,
        "components": {
            COMPONENT_ID: {
                "hit": True,
                "reason": None,
                "verification_report": _verification_report(),
                "license_scan": _license_scan(),
                "secret_scan": _secret_scan(False, []),
                "environment_changes": [],
            }
        },
        "capabilities": {},
        "secret_scan": top_secret_scan,
        "not_ready_reasons": ["secret scan flagged"] if flagged else [],
    }


def _write_fake_tracker(repo_root, report, log_path):
    target = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(report) + "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(LOG_PATH, 'a') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    import copy\n"
        "    return copy.deepcopy(REPORT)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    target.write_text(source)
    (repo_root / "specs").mkdir(parents=True, exist_ok=True)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "-c", "commit.gpgsign=false", *args],
        cwd=str(repo_root), check=True, capture_output=True,
    )


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    # Never discover an enclosing git repository above tmp_path.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    return repo_root, tmp_path / "tracker_calls.log"


def _assert_tracker_ran(log_path):
    assert log_path.is_file()
    assert log_path.read_text().strip() != ""


def _assert_empty_git_fields(packet):
    assert not field(packet, "spec_diff")
    ec = field(packet, "exemption_changes")
    assert list(field(ec, "sealed")) == []
    assert list(field(ec, "pinned_overrides")) == []


def _assert_provenance_fields(packet):
    assert list(field(packet, "changed_requirements")) == ["R-FOO-002"]
    assert list(field(packet, "regenerated_components")) == [COMPONENT_ID]

    vr = field(packet, "verification_results")
    assert set(vr.keys()) == {COMPONENT_ID}
    assert field(vr[COMPONENT_ID], "component_id") == COMPONENT_ID
    assert field(vr[COMPONENT_ID], "overall") == "pass"

    hits = field(packet, "provenance_hit_status")
    assert dict(hits) == {COMPONENT_ID: True}

    assert dict(field(packet, "capability_scenarios")) == {}


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_clean_merge_still_produces_packet(isolated):
    repo_root, log_path = isolated
    _write_fake_tracker(repo_root, _verify_report(_secret_scan(False, [])), log_path)
    (repo_root / "README.md").write_text("fixture\n")
    _git(repo_root, "init", "-q")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "initial")

    packet = review_packet_builder.build_review_packet(list(CHANGED_IDS), repo_root)

    assert packet is not None
    _assert_tracker_ran(log_path)
    _assert_provenance_fields(packet)
    flags = field(packet, "compliance_flags")
    assert list(field(flags, "license_scan")) == []
    assert list(field(flags, "secret_scan")) == []


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_zero_commit_repo_produces_packet_with_empty_git_fields(isolated):
    repo_root, log_path = isolated
    _write_fake_tracker(repo_root, _verify_report(_secret_scan(False, [])), log_path)
    _git(repo_root, "init", "-q")

    packet = review_packet_builder.build_review_packet(list(CHANGED_IDS), repo_root)

    assert packet is not None
    _assert_tracker_ran(log_path)
    _assert_empty_git_fields(packet)
    _assert_provenance_fields(packet)


def test_non_git_repo_root_produces_full_packet(isolated):
    repo_root, log_path = isolated
    match = {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}
    top_scan = _secret_scan(True, [match])
    _write_fake_tracker(repo_root, _verify_report(top_scan), log_path)
    assert not (repo_root / ".git").exists()

    packet = review_packet_builder.build_review_packet(list(CHANGED_IDS), repo_root)

    assert packet is not None
    _assert_tracker_ran(log_path)
    _assert_empty_git_fields(packet)
    _assert_provenance_fields(packet)

    flags = field(packet, "compliance_flags")
    assert list(field(flags, "license_scan")) == []
    secret_entries = list(field(flags, "secret_scan"))
    assert len(secret_entries) == 1
    entry = secret_entries[0]
    assert field(entry, "component_id") is None
    result = field(entry, "result")
    assert field(result, "flagged") is True
    matches = list(field(result, "matches"))
    assert len(matches) == 1
    assert field(matches[0], "file") == "a/b.py"
    assert field(matches[0], "line") == 3