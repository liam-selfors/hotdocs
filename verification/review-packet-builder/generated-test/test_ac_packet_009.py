# hotdocs-criterion: sha256:bab4b918c5bf906dc154e95cf84569b5119556632fe6ebe9b51dbafd81496cd0
import os
import subprocess
from pathlib import Path

import review_packet_builder


EXPECTED_KEYS = [
    "spec_diff",
    "changed_requirements",
    "regenerated_components",
    "verification_results",
    "compliance_flags",
    "provenance_hit_status",
    "capability_scenarios",
    "exemption_changes",
    "screenshots",
    "residual_risk",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def plain_report():
    return {
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": {"overall": "pass", "mutation_score": 1.0, "criteria": []},
                "license_scan": {"component_id": "comp-foo", "evaluated": True, "blocked": False, "matches": []},
                "secret_scan": None,
            },
        },
        "scope": "blast-radius",
        "ready": True,
        "capabilities": {},
        "secret_scan": {"scope": "full", "flagged": False, "matches": []},
        "not_ready_reasons": [],
        "notes": [],
    }


def write_tracker(repo_root, report, log_path):
    d = Path(repo_root) / "gen" / "provenance-tracker"
    d.mkdir(parents=True, exist_ok=True)
    src = (
        "REPORT = " + repr(report) + "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (d / "provenance_tracker.py").write_text(src, encoding="utf-8")


def git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
         "-c", "commit.gpgsign=false", *args],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def assert_all_keys(packet):
    assert packet is not None
    for key in EXPECTED_KEYS:
        field(packet, key)


def test_clean_merge_still_produces_packet(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker.log"
    git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("hello\n", encoding="utf-8")
    write_tracker(repo_root, plain_report(), log_path)
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "initial")

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert_all_keys(packet)
    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8")
    assert list(field(packet, "regenerated_components")) == ["comp-foo"]
    flags = field(packet, "compliance_flags")
    assert list(field(flags, "license_scan")) == []
    assert list(field(flags, "secret_scan")) == []
    assert list(field(packet, "residual_risk")) == []
    assert dict(field(packet, "provenance_hit_status")) == {"comp-foo": True}


def test_zero_commit_repo_still_produces_packet(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker.log"
    git(repo_root, "init", "-b", "main")
    write_tracker(repo_root, plain_report(), log_path)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert_all_keys(packet)
    assert field(packet, "spec_diff") == ""
    ex = field(packet, "exemption_changes")
    assert list(field(ex, "sealed")) == []
    assert list(field(ex, "pinned_overrides")) == []
    assert list(field(packet, "regenerated_components")) == ["comp-foo"]


def test_non_git_repo_root_still_produces_full_packet(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    # Prevent git from discovering any enclosing repository above repo_root.
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    monkeypatch.delenv("GIT_DIR", raising=False)
    monkeypatch.delenv("GIT_WORK_TREE", raising=False)
    assert not (repo_root / ".git").exists()

    log_path = tmp_path / "tracker.log"
    report = plain_report()
    flagged_scan = {
        "scope": "full",
        "flagged": True,
        "matches": [{"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}],
    }
    report["secret_scan"] = flagged_scan
    cap_report = {"P-ZERO-EDIT": {"overall": "pass", "scenarios": []}}
    report["capabilities"] = {"P-ZERO-EDIT": {"capability_scenario_report": cap_report}}
    write_tracker(repo_root, report, log_path)

    packet = review_packet_builder.build_review_packet(["comp-foo", "R-FOO-002"], repo_root)

    assert_all_keys(packet)
    assert "check_readiness" in log_path.read_text(encoding="utf-8")

    assert list(field(packet, "changed_requirements")) == ["R-FOO-002"]
    assert list(field(packet, "regenerated_components")) == ["comp-foo"]
    assert dict(field(packet, "verification_results")) == {
        "comp-foo": {"overall": "pass", "mutation_score": 1.0, "criteria": []}
    }

    flags = field(packet, "compliance_flags")
    assert list(field(flags, "license_scan")) == []
    secret = list(field(flags, "secret_scan"))
    assert len(secret) == 1
    assert field(secret[0], "component_id") is None
    assert field(secret[0], "result") == flagged_scan

    assert dict(field(packet, "provenance_hit_status")) == {"comp-foo": True}
    caps = dict(field(packet, "capability_scenarios"))
    assert list(caps.keys()) == ["P-ZERO-EDIT"]
    assert caps["P-ZERO-EDIT"] == cap_report

    assert field(packet, "spec_diff") == ""
    ex = field(packet, "exemption_changes")
    assert list(field(ex, "sealed")) == []
    assert list(field(ex, "pinned_overrides")) == []