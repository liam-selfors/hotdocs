# hotdocs-criterion: sha256:7a759eca024817c007b40c96ded68d3db44f224446a34a882560017816b41ff8
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test User", "-c", "user.email=test@example.com", *args],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
        text=True,
    )


def _verification_report(component_id, mutation_score):
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": mutation_score,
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


def _license_scan(component_id):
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


def _secret_scan():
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


def _hit(component_id, mutation_score):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id, mutation_score),
        "license_scan": _license_scan(component_id),
        "secret_scan": _secret_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _write_tracker(repo_root, report, log_path):
    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True, exist_ok=True)
    source = (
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
    (tracker_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


def test_ac_packet_008_residual_risk_includes_mutation_score_below_one(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker.log"

    report = {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-foo": _hit("comp-foo", 0.9)},
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [],
        "notes": [],
    }
    _write_tracker(repo_root, report, log_path)

    _git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    _git(repo_root, "checkout", "-b", "work")
    spec_dir = repo_root / "specs" / "components" / "foo"
    spec_dir.mkdir(parents=True)
    (spec_dir / "notes.txt").write_text("changed\n", encoding="utf-8")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "work change")

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8")

    residual = field(packet, "residual_risk")
    assert isinstance(residual, list)
    entries = [
        (field(entry, "component_id"), field(entry, "message"))
        for entry in residual
    ]
    for entry in residual:
        assert not isinstance(entry, str)
    assert ("comp-foo", "mutation_score 0.9 < 1.0 despite overall=pass") in entries