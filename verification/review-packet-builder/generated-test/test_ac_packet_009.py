# hotdocs-criterion: sha256:af86702f472cc9b2855adb1e1f6c6b00022fcc3a7c7156f699d0d57b6f8a3635
"""AC-PACKET-009: a review packet is always produced, never skipped.

Covers R-PACKET-009: a clean merge still yields a packet; a repo with zero
commits, or a repo_root that is not a git repository at all, yields a
packet with an empty spec_diff and empty exemption_changes, with every
provenance-tracker-derived field still populated correctly.
"""

import subprocess
from pathlib import Path

import pytest

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------------------
# Stand-in shapes (specs/architecture/stand-in-shapes.md)
# ---------------------------------------------------------------------------

def make_v(component_id):
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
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
        "containment": "contained by the caller",
        "overall": "pass",
    }


def make_l(component_id):
    return {
        "component_id": component_id,
        "gate_version": "ls@1",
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


def make_s():
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_flagged_s():
    s = make_s()
    s["flagged"] = True
    s["matches"] = [
        {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}
    ]
    return s


def make_hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_v(component_id),
        "license_scan": make_l(component_id),
        "secret_scan": make_s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def plain_report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-foo": make_hit("comp-foo")},
        "capabilities": {},
        "secret_scan": make_s(),
        "not_ready_reasons": [],
        "notes": [],
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def write_tracker_stand_in(repo_root, report, log_path):
    target = Path(repo_root) / "gen" / "provenance-tracker" / "provenance_tracker.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "import copy\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,"
        " llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness ' + repr(changed_ids) + '\\n')\n"
        "    return copy.deepcopy(REPORT)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    target.write_text(source, encoding="utf-8")
    return target


def run_git(repo_root, *args):
    return subprocess.run(
        [
            "git",
            "-c", "user.name=Packet Test",
            "-c", "user.email=packet-test@example.invalid",
            "-c", "commit.gpgsign=false",
            *args,
        ],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
        text=True,
    )


@pytest.fixture(autouse=True)
def isolate_git(monkeypatch, tmp_path):
    # Keep git from discovering any repository above the temporary directory.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.resolve().parent))
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)


def read_log(log_path):
    if not Path(log_path).is_file():
        return []
    return [line for line in Path(log_path).read_text(encoding="utf-8").splitlines() if line]


# ---------------------------------------------------------------------------
# Scenario 1: a fully clean merge still produces a packet
# ---------------------------------------------------------------------------

def test_clean_merge_still_produces_packet(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker.log"

    run_git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")
    write_tracker_stand_in(repo_root, plain_report(), log_path)
    run_git(repo_root, "add", "-A")
    run_git(repo_root, "commit", "-m", "initial")

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert packet is not None
    assert read_log(log_path), "provenance-tracker stand-in was never called"

    assert list(field(packet, "regenerated_components")) == ["comp-foo"]
    assert field(packet, "changed_requirements") == []
    assert field(packet, "verification_results") == {"comp-foo": make_v("comp-foo")}
    assert field(packet, "provenance_hit_status") == {"comp-foo": True}
    flags = field(packet, "compliance_flags")
    assert field(flags, "license_scan") == []
    assert field(flags, "secret_scan") == []
    assert field(packet, "capability_scenarios") == {}
    assert field(packet, "residual_risk") == []
    assert isinstance(field(packet, "spec_diff"), str)
    exemptions = field(packet, "exemption_changes")
    assert list(field(exemptions, "sealed")) == []
    assert list(field(exemptions, "pinned_overrides")) == []


# ---------------------------------------------------------------------------
# Scenario 2: a git repo with zero commits
# ---------------------------------------------------------------------------

def test_repo_with_zero_commits_produces_packet(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker.log"

    run_git(repo_root, "init", "-b", "main")
    write_tracker_stand_in(repo_root, plain_report(), log_path)

    head = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    assert head.returncode != 0, "fixture repo unexpectedly has a HEAD commit"

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert packet is not None
    assert read_log(log_path), "provenance-tracker stand-in was never called"

    assert field(packet, "spec_diff") == ""
    exemptions = field(packet, "exemption_changes")
    assert list(field(exemptions, "sealed")) == []
    assert list(field(exemptions, "pinned_overrides")) == []

    assert list(field(packet, "regenerated_components")) == ["comp-foo"]
    assert field(packet, "provenance_hit_status") == {"comp-foo": True}


# ---------------------------------------------------------------------------
# Scenario 3: repo_root is not a git repository at all
# ---------------------------------------------------------------------------

def test_non_git_repo_root_produces_full_packet(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker.log"

    report = plain_report()
    flagged = make_flagged_s()
    report["secret_scan"] = flagged
    write_tracker_stand_in(repo_root, report, log_path)

    assert not (repo_root / ".git").exists()
    probe = subprocess.run(
        ["git", "rev-parse", "--git-dir"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    assert probe.returncode != 0, "repo_root is unexpectedly inside a git repository"

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert packet is not None
    assert read_log(log_path), "provenance-tracker stand-in was never called"

    # Fields derived from changed_ids and provenance-tracker alone.
    assert field(packet, "changed_requirements") == []
    assert list(field(packet, "regenerated_components")) == ["comp-foo"]
    assert field(packet, "verification_results") == {"comp-foo": make_v("comp-foo")}
    assert field(packet, "provenance_hit_status") == {"comp-foo": True}
    assert field(packet, "capability_scenarios") == {}

    flags = field(packet, "compliance_flags")
    assert field(flags, "license_scan") == []
    secret_entries = list(field(flags, "secret_scan"))
    assert len(secret_entries) == 1
    entry = secret_entries[0]
    assert field(entry, "component_id") is None
    assert field(entry, "result") == flagged

    # Git-derived fields are empty rather than raising.
    assert field(packet, "spec_diff") == ""
    exemptions = field(packet, "exemption_changes")
    assert list(field(exemptions, "sealed")) == []
    assert list(field(exemptions, "pinned_overrides")) == []