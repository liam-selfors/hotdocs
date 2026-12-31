# hotdocs-criterion: sha256:68032b37dc46a5bfe5a13eea917d0c19c11f5d234315f83aa5b22ad92927e89f
"""AC-PACKET-006: provenance_hit_status reflects a hit and a miss, per component."""

import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def _verification_report(component_id):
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


def _hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id),
        "license_scan": _license_scan(component_id),
        "secret_scan": _secret_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _miss():
    return {
        "hit": False,
        "reason": "code differs",
        "verification_report": None,
        "license_scan": None,
        "secret_scan": None,
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-foo": _hit("comp-foo"), "comp-bar": _miss()},
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [],
        "notes": [],
    }


def _build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker_calls.log"

    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True)
    source = (
        "from pathlib import Path\n"
        "\n"
        "_LOG = " + repr(str(log_path)) + "\n"
        "_REPORT = " + repr(_report()) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    with open(_LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('check_readiness\\n')\n"
        "    return _REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")
    (repo_root / "README.md").write_text("fixture\n", encoding="utf-8")

    _git(repo_root, "init", "-b", "main")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    return repo_root, log_path


def test_provenance_hit_status_reflects_hit_and_miss_per_component(tmp_path):
    repo_root, log_path = _build_repo(tmp_path)

    packet = review_packet_builder.build_review_packet(["comp-foo", "comp-bar"], repo_root)

    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8")

    status = field(packet, "provenance_hit_status")
    assert dict(status) == {"comp-foo": True, "comp-bar": False}
    assert status["comp-foo"] is True
    assert status["comp-bar"] is False


def test_provenance_hit_status_markdown_names_each_component(tmp_path, capsys):
    repo_root, log_path = _build_repo(tmp_path)

    code = review_packet_builder.main(
        [
            "review-packet",
            "build",
            "--changed=comp-foo",
            "--changed=comp-bar",
            "--repo-root=" + str(repo_root),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0

    lines = out.splitlines()
    assert "## Provenance Hit Status" in [line.rstrip() for line in lines]
    start = [line.rstrip() for line in lines].index("## Provenance Hit Status")
    section = []
    for line in lines[start + 1:]:
        if line.startswith("## ") or line.startswith("### "):
            break
        if line.strip():
            section.append(line)

    foo_lines = [line for line in section if "comp-foo" in line]
    bar_lines = [line for line in section if "comp-bar" in line]
    assert foo_lines, section
    assert bar_lines, section
    # Each component's status is stated on its own line, and the two differ.
    assert set(foo_lines).isdisjoint(set(bar_lines))
    assert foo_lines[0].replace("comp-foo", "X") != bar_lines[0].replace("comp-bar", "X")