# hotdocs-criterion: sha256:a93af56d8467ffa93c094562ddd1dba551fb41f59a0ec40a47c24a36fbc08614
import json
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        + list(args),
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def _plain_report(verification_report=None):
    if verification_report is None:
        verification_report = {"overall": "pass", "mutation_score": 1.0, "criteria": []}
    return {
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": verification_report,
                "license_scan": {
                    "component_id": "comp-foo",
                    "evaluated": True,
                    "blocked": False,
                    "matches": [],
                },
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


def _ordered_verification_report():
    report = {}
    report["z"] = 1
    report["overall"] = "pass"
    report["mutation_score"] = 0.9
    report["a"] = 2
    return report


def _make_repo(tmp_path, body):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True)
    src = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, "
        "llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        + body
        + "\n\n"
        + "def last_requirement_failures(component_id, repo_root):\n"
        + "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(src, encoding="utf-8")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")
    _git(repo_root, "init", "-b", "main")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    return repo_root


def _scenario_repo(tmp_path):
    report = _plain_report(_ordered_verification_report())
    return _make_repo(tmp_path, "    return " + repr(report) + "\n")


def _raising_repo(tmp_path):
    return _make_repo(
        tmp_path,
        "    raise ValueError("
        + repr("P-FOO needs a fresh run; pass --model")
        + ")\n",
    )


def _section(text, heading):
    lines = text.splitlines()
    out = []
    inside = False
    for line in lines:
        if inside:
            if line.startswith("## ") or line.startswith("### "):
                break
            out.append(line)
        elif line.strip() == heading:
            inside = True
    assert inside, "heading not found: " + heading
    return "\n".join(out)


def test_json_packet_has_real_content(tmp_path, capsys):
    repo_root = _scenario_repo(tmp_path)
    capsys.readouterr()
    rc = review_packet_builder.main(
        [
            "review-packet",
            "build",
            "--changed=R-FOO-001",
            "--repo-root=" + str(repo_root),
            "--format=json",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    packet = json.loads(out)

    vr = field(packet, "verification_results")
    assert "comp-foo" in vr
    assert vr["comp-foo"] == {"z": 1, "overall": "pass", "mutation_score": 0.9, "a": 2}

    risks = field(packet, "residual_risk")
    assert isinstance(risks, list)
    assert len(risks) >= 1
    foo_risks = [r for r in risks if field(r, "component_id") == "comp-foo"]
    assert foo_risks
    for r in foo_risks:
        msg = field(r, "message")
        assert isinstance(msg, str) and msg.strip()

    ex = field(packet, "exemption_changes")
    assert "sealed" in ex
    assert "pinned_overrides" in ex
    assert isinstance(ex["sealed"], list)
    assert isinstance(ex["pinned_overrides"], list)
    assert ex["sealed"] == []
    assert ex["pinned_overrides"] == []


def test_separate_flag_values_and_repeated_changed(tmp_path, capsys):
    repo_root = _scenario_repo(tmp_path)
    capsys.readouterr()
    rc = review_packet_builder.main(
        [
            "review-packet",
            "build",
            "--changed",
            "R-FOO-001",
            "--changed",
            "comp-foo",
            "--repo-root",
            str(repo_root),
            "--format",
            "json",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    packet = json.loads(out)
    assert field(packet, "changed_requirements") == ["R-FOO-001"]


def test_usage_errors_return_2(tmp_path, capsys):
    repo_root = _scenario_repo(tmp_path)
    root = str(repo_root)
    cases = [
        ["review-packet", "build", "--repo-root=" + root],
        ["review-packet", "serve", "--changed=R-FOO-001"],
        ["review-packet"],
        ["review-packet", "build", "--repo-root=" + root, "--changed"],
        ["review-packet", "build", "--changed=R-FOO-001", "--repo-root"],
        [
            "review-packet",
            "build",
            "--changed=R-FOO-001",
            "--repo-root=" + root,
            "--format",
        ],
    ]
    for argv in cases:
        capsys.readouterr()
        rc = review_packet_builder.main(list(argv))
        capsys.readouterr()
        assert rc == 2, argv


def test_bogus_format_returns_2(tmp_path, capsys):
    repo_root = _scenario_repo(tmp_path)
    capsys.readouterr()
    rc = review_packet_builder.main(
        [
            "review-packet",
            "build",
            "--changed=R-FOO-001",
            "--repo-root=" + str(repo_root),
            "--format=bogus",
        ]
    )
    capsys.readouterr()
    assert rc == 2


def test_check_readiness_value_error_returns_1(tmp_path, capsys):
    repo_root = _raising_repo(tmp_path)
    capsys.readouterr()
    rc = review_packet_builder.main(
        [
            "review-packet",
            "build",
            "--changed=R-FOO-001",
            "--repo-root=" + str(repo_root),
        ]
    )
    capsys.readouterr()
    assert rc == 1


def test_verification_result_keys_sorted_in_both_formats(tmp_path, capsys):
    repo_root = _scenario_repo(tmp_path)

    capsys.readouterr()
    rc = review_packet_builder.main(
        [
            "review-packet",
            "build",
            "--changed=R-FOO-001",
            "--repo-root=" + str(repo_root),
            "--format=json",
        ]
    )
    out_json = capsys.readouterr().out
    assert rc == 0
    vr_idx = out_json.index('"verification_results"')
    tail = out_json[vr_idx:]
    a_idx = tail.index('"a"')
    z_idx = tail.index('"z"')
    assert a_idx < z_idx

    capsys.readouterr()
    rc = review_packet_builder.main(
        [
            "review-packet",
            "build",
            "--changed=R-FOO-001",
            "--repo-root=" + str(repo_root),
        ]
    )
    out_md = capsys.readouterr().out
    assert rc == 0
    section = _section(out_md, "## Verification Results")
    assert "comp-foo" in section
    a_idx = section.index('"a"')
    z_idx = section.index('"z"')
    assert a_idx < z_idx