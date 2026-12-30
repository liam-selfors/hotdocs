# hotdocs-criterion: sha256:70e44906b192cf3b614d80e3d61386833077a3c2204843b02fdcf05090e5cb68
"""AC-PACKET-006: provenance_hit_status reflects a hit and a miss, per component."""

import json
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


def _report():
    hit_entry = {
        "hit": True,
        "reason": None,
        "verification_report": {"overall": "pass", "mutation_score": 1.0, "criteria": []},
        "license_scan": {"component_id": "comp-foo", "evaluated": True, "blocked": False, "matches": []},
        "secret_scan": None,
    }
    miss_entry = {
        "hit": False,
        "reason": "code differs",
        "verification_report": {"overall": "pass", "mutation_score": 1.0, "criteria": []},
        "license_scan": {"component_id": "comp-bar", "evaluated": True, "blocked": False, "matches": []},
        "secret_scan": None,
    }
    return {
        "components": {
            "comp-foo": hit_entry,
            "comp-bar": miss_entry,
        },
        "scope": "blast-radius",
        "ready": True,
        "capabilities": {},
        "secret_scan": {"scope": "full", "flagged": False, "matches": []},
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
        "    import copy\n"
        "    return copy.deepcopy(_REPORT)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")

    specs_dir = repo_root / "specs"
    specs_dir.mkdir()
    (specs_dir / "README.md").write_text("# Specs\n", encoding="utf-8")

    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo_root), check=True, capture_output=True)
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    return repo_root, log_path


def test_ac_packet_006_provenance_hit_status_per_component(tmp_path):
    repo_root, log_path = _build_repo(tmp_path)

    packet = review_packet_builder.build_review_packet(["comp-foo", "comp-bar"], repo_root)

    assert log_path.is_file()
    assert "check_readiness" in log_path.read_text(encoding="utf-8")

    status = field(packet, "provenance_hit_status")
    status = dict(status)
    assert set(status.keys()) == {"comp-foo", "comp-bar"}
    assert status["comp-foo"] is True
    assert status["comp-bar"] is False


def test_ac_packet_006_provenance_hit_status_json_cli(tmp_path, capsys):
    repo_root, _ = _build_repo(tmp_path)

    code = review_packet_builder.main([
        "review-packet", "build",
        "--changed=comp-foo", "--changed=comp-bar",
        "--repo-root=" + str(repo_root),
        "--format=json",
    ])
    out = capsys.readouterr().out
    assert code == 0
    doc = json.loads(out)
    assert doc["provenance_hit_status"] == {"comp-foo": True, "comp-bar": False}


def _section(text, heading):
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.strip() == heading:
            start = i + 1
            break
    assert start is not None, "missing heading " + heading
    body = []
    for line in lines[start:]:
        if line.startswith("## ") or line.startswith("### "):
            break
        if line.strip():
            body.append(line)
    return body


def test_ac_packet_006_provenance_hit_status_markdown_visible(tmp_path, capsys):
    repo_root, _ = _build_repo(tmp_path)

    code = review_packet_builder.main([
        "review-packet", "build",
        "--changed", "comp-foo", "--changed", "comp-bar",
        "--repo-root", str(repo_root),
    ])
    out = capsys.readouterr().out
    assert code == 0

    body = _section(out, "## Provenance Hit Status")
    foo_lines = [line for line in body if "comp-foo" in line]
    bar_lines = [line for line in body if "comp-bar" in line]
    assert foo_lines, "comp-foo's provenance-hit status is not shown"
    assert bar_lines, "comp-bar's provenance-hit status is not shown"
    # Each component's status is stated explicitly, and the two differ visibly.
    assert foo_lines[0] != bar_lines[0].replace("comp-bar", "comp-foo")