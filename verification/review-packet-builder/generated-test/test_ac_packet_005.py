# hotdocs-criterion: sha256:735f4c59e4a7a316bd95a60cd2c15763a33bdeeef8d0ae337a312bb6d0a715fb
import copy
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def make_s(flagged=False):
    s = {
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
    if flagged:
        s["flagged"] = True
        s["matches"] = [
            {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}
        ]
    return s


def make_hit(component_id, secret_scan=None):
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_v(component_id),
        "license_scan": make_l(component_id),
        "secret_scan": secret_scan if secret_scan is not None else make_s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def plain_report(component_secret_scan=None, top_secret_scan=None):
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-foo": make_hit("comp-foo", component_secret_scan)},
        "capabilities": {},
        "secret_scan": top_secret_scan if top_secret_scan is not None else make_s(),
        "not_ready_reasons": [],
        "notes": [],
    }


def git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"] + list(args),
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def make_repo(tmp_path, report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n")
    git(repo_root, "add", "README.md")
    git(repo_root, "commit", "-m", "initial")

    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True)
    source = (
        "import copy\n"
        "\n"
        "REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    return copy.deepcopy(REPORT)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(source)
    return repo_root


def compliance_flags(packet):
    return field(packet, "compliance_flags")


def test_clean_scans_give_explicitly_empty_sections(tmp_path):
    report = plain_report()
    repo_root = make_repo(tmp_path, report)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    if isinstance(packet, dict):
        assert "compliance_flags" in packet
    flags = compliance_flags(packet)
    assert flags is not None
    if isinstance(flags, dict):
        assert "license_scan" in flags
        assert "secret_scan" in flags
    assert field(flags, "license_scan") == []
    assert field(flags, "secret_scan") == []


def test_component_stored_secret_scan_is_never_read(tmp_path):
    report = plain_report(component_secret_scan=make_s(flagged=True), top_secret_scan=make_s())
    repo_root = make_repo(tmp_path, report)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    flags = compliance_flags(packet)
    assert field(flags, "secret_scan") == []


def test_flagged_fresh_scan_is_one_entry_with_null_component(tmp_path):
    s = make_s(flagged=True)
    report = plain_report(top_secret_scan=s)
    repo_root = make_repo(tmp_path, report)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    flags = compliance_flags(packet)
    secret = field(flags, "secret_scan")
    assert isinstance(secret, list)
    assert len(secret) == 1
    entry = secret[0]
    assert field(entry, "component_id") is None
    assert field(entry, "result") == copy.deepcopy(s)
    if isinstance(entry, dict):
        assert entry == {"component_id": None, "result": s}