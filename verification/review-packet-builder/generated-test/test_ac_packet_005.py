# hotdocs-criterion: sha256:61ebb7b1214b0578599a0ef66365b5817a81ff7e10fe0cedace36c7c28a00376
import copy
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _plain_report():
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


def _flagged_secret_scan():
    return {
        "scope": "full",
        "flagged": True,
        "matches": [
            {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}
        ],
    }


def _git(repo_root, *args):
    subprocess.run(
        [
            "git",
            "-c", "user.name=Test User",
            "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false",
        ]
        + list(args),
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def _tracker_source(report, log_path):
    return (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(" + repr(str(log_path)) + ", 'a') as f:\n"
        "        f.write(" + repr("check_readiness\n") + ")\n"
        "    return " + repr(report) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )


def _make_repo(tmp_path, report):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker_calls.log"
    _git(repo_root, "init", "-b", "main")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")
    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True)
    (tracker_dir / "provenance_tracker.py").write_text(
        _tracker_source(report, log_path), encoding="utf-8"
    )
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "init")
    return repo_root, log_path


def _build(tmp_path, report):
    repo_root, log_path = _make_repo(tmp_path, report)
    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)
    assert log_path.is_file(), "the provenance-tracker stand-in was never called"
    assert "check_readiness" in log_path.read_text(encoding="utf-8")
    return packet


def test_clean_scans_give_explicit_empty_compliance_flags(tmp_path):
    packet = _build(tmp_path, _plain_report())

    if isinstance(packet, dict):
        assert "compliance_flags" in packet
    flags = field(packet, "compliance_flags")
    assert flags is not None

    if isinstance(flags, dict):
        assert "license_scan" in flags
        assert "secret_scan" in flags
    license_scan = field(flags, "license_scan")
    secret_scan = field(flags, "secret_scan")
    assert license_scan is not None
    assert secret_scan is not None
    assert list(license_scan) == []
    assert list(secret_scan) == []


def test_component_stored_secret_scan_is_never_read(tmp_path):
    report = _plain_report()
    report["components"]["comp-foo"]["secret_scan"] = _flagged_secret_scan()
    report["secret_scan"] = {"scope": "full", "flagged": False, "matches": []}

    packet = _build(tmp_path, report)

    flags = field(packet, "compliance_flags")
    secret_scan = field(flags, "secret_scan")
    assert secret_scan is not None
    assert list(secret_scan) == []


def test_flagged_repository_secret_scan_is_one_entry_with_null_component(tmp_path):
    report = _plain_report()
    s = _flagged_secret_scan()
    report["secret_scan"] = copy.deepcopy(s)

    packet = _build(tmp_path, report)

    flags = field(packet, "compliance_flags")
    secret_scan = list(field(flags, "secret_scan"))
    assert len(secret_scan) == 1
    entry = secret_scan[0]
    if isinstance(entry, dict):
        assert set(entry.keys()) == {"component_id", "result"}
    assert field(entry, "component_id") is None
    result = field(entry, "result")
    if not isinstance(result, dict) and hasattr(result, "to_dict"):
        result = result.to_dict()
    assert result == s