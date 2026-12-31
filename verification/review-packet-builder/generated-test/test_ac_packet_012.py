# hotdocs-criterion: sha256:a12321a17844c15c885db805715b1a77e9a32df6d3b23df74ae3d438ad89afc4
import json
import subprocess
from pathlib import Path

import pytest

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _verification_report():
    # Keys "z", "overall", "mutation_score", "a" in that relative order;
    # every other field is stand-in-shapes.md's V value.
    return {
        "z": 1,
        "overall": "pass",
        "mutation_score": 0.9,
        "component_id": "comp-foo",
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": 10,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "a": 2,
    }


def _license_scan():
    return {
        "component_id": "comp-foo",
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


def _report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": _verification_report(),
                "license_scan": _license_scan(),
                "secret_scan": _secret_scan(),
                "environment_changes": [],
                "environment_error": None,
                "code_changes": [],
                "notes": [],
            }
        },
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [],
        "notes": [],
    }


def _tracker_source(body):
    return (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False,\n"
        "                    rerun=None):\n"
        + body
        + "\n\n\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )


def _git(repo, *args):
    subprocess.run(
        [
            "git",
            "-c", "user.name=Test User",
            "-c", "user.email=test@example.com",
            "-c", "commit.gpgsign=false",
            *args,
        ],
        cwd=str(repo),
        check=True,
        capture_output=True,
    )


def _make_repo(tmp_path, tracker_body):
    repo = tmp_path / "repo"
    repo.mkdir()
    tracker_dir = repo / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True)
    (tracker_dir / "provenance_tracker.py").write_text(
        _tracker_source(tracker_body), encoding="utf-8"
    )
    (repo / "README.md").write_text("fixture\n", encoding="utf-8")
    _git(repo, "init", "-b", "main")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "init")
    return repo


def _good_repo(tmp_path):
    return _make_repo(tmp_path, "    return " + repr(_report()))


def _raising_repo(tmp_path):
    return _make_repo(
        tmp_path,
        "    raise ValueError("
        + repr("capability P-ZERO-EDIT needs a fresh run; pass --model")
        + ")",
    )


def _section(text, heading):
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.rstrip() == heading:
            start = i
            break
    assert start is not None, "heading not found: " + heading + "\n" + text
    out = []
    for line in lines[start + 1:]:
        if line.startswith("## ") or line.startswith("### "):
            break
        out.append(line)
    return out


def test_json_packet_has_real_content(tmp_path, capsys):
    repo = _good_repo(tmp_path)
    capsys.readouterr()
    rc = review_packet_builder.main(
        [
            "review-packet", "build", "--changed=R-FOO-001",
            "--repo-root=" + str(repo), "--format=json",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    packet = json.loads(out)

    vr = packet["verification_results"]
    assert "comp-foo" in vr
    assert vr["comp-foo"] == _verification_report()

    rr = packet["residual_risk"]
    assert rr == [
        {
            "component_id": "comp-foo",
            "message": "mutation_score 0.9 < 1.0 despite overall=pass",
        }
    ]

    ex = packet["exemption_changes"]
    assert "sealed" in ex
    assert "pinned_overrides" in ex
    assert ex["sealed"] == []
    assert ex["pinned_overrides"] == []


def test_repeated_changed_with_separate_values(tmp_path, capsys):
    repo = _good_repo(tmp_path)
    capsys.readouterr()
    rc = review_packet_builder.main(
        [
            "review-packet", "build",
            "--changed", "R-FOO-001",
            "--changed", "comp-foo",
            "--repo-root", str(repo),
            "--format", "json",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    packet = json.loads(out)
    assert packet["changed_requirements"] == ["R-FOO-001"]


@pytest.mark.parametrize(
    "case",
    [
        "no-changed",
        "serve",
        "no-subcommand",
        "bare-changed",
        "bare-repo-root",
        "bare-format",
    ],
)
def test_usage_errors_return_2(tmp_path, capsys, case):
    repo = _good_repo(tmp_path)
    root = str(repo)
    argvs = {
        "no-changed": ["review-packet", "build", "--repo-root=" + root],
        "serve": ["review-packet", "serve", "--changed=R-FOO-001"],
        "no-subcommand": ["review-packet"],
        "bare-changed": [
            "review-packet", "build", "--repo-root=" + root, "--changed",
        ],
        "bare-repo-root": [
            "review-packet", "build", "--changed=R-FOO-001", "--repo-root",
        ],
        "bare-format": [
            "review-packet", "build", "--changed=R-FOO-001",
            "--repo-root=" + root, "--format",
        ],
    }
    rc = review_packet_builder.main(argvs[case])
    assert rc == 2


def test_invalid_format_returns_2(tmp_path, capsys):
    repo = _good_repo(tmp_path)
    rc = review_packet_builder.main(
        [
            "review-packet", "build", "--changed=R-FOO-001",
            "--repo-root=" + str(repo), "--format=bogus",
        ]
    )
    assert rc == 2


def test_check_readiness_value_error_returns_1(tmp_path, capsys):
    repo = _raising_repo(tmp_path)
    rc = review_packet_builder.main(
        [
            "review-packet", "build", "--changed=R-FOO-001",
            "--repo-root=" + str(repo),
        ]
    )
    assert rc == 1


def test_verification_result_keys_sorted_in_both_formats(tmp_path, capsys):
    repo = _good_repo(tmp_path)

    capsys.readouterr()
    rc = review_packet_builder.main(
        [
            "review-packet", "build", "--changed=R-FOO-001",
            "--repo-root=" + str(repo), "--format=json",
        ]
    )
    out = capsys.readouterr().out
    assert rc == 0
    packet = json.loads(out)
    keys = list(packet["verification_results"]["comp-foo"].keys())
    assert keys.index("a") < keys.index("z")
    assert out.index('"a": 2') < out.index('"z": 1')

    rc = review_packet_builder.main(
        [
            "review-packet", "build", "--changed=R-FOO-001",
            "--repo-root=" + str(repo),
        ]
    )
    md = capsys.readouterr().out
    assert rc == 0
    section = _section(md, "## Verification Results")
    entry_idx = None
    for i, line in enumerate(section):
        if line.startswith("- ") and "comp-foo" in line:
            entry_idx = i
            break
    assert entry_idx is not None, md
    text = "\n".join(section[entry_idx:])
    assert '"a"' in text
    assert '"z"' in text
    assert text.index('"a"') < text.index('"z"')