# hotdocs-criterion: sha256:3c35e4fa5942cddaf52dd278078b4823c607c2861158309e2c09216d8f19d143
"""AC-PACKET-003: regenerated_components lists exactly the keys of
provenance-tracker's VerifyReport.components."""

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
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _component_entry(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": {
            "overall": "pass",
            "mutation_score": 1.0,
            "criteria": [],
        },
        "license_scan": {
            "component_id": component_id,
            "evaluated": True,
            "blocked": False,
            "matches": [],
        },
        "secret_scan": None,
    }


def _report():
    return {
        "components": {
            "comp-foo": _component_entry("comp-foo"),
            "comp-bar": _component_entry("comp-bar"),
        },
        "scope": "blast-radius",
        "ready": True,
        "capabilities": {},
        "secret_scan": {"scope": "full", "flagged": False, "matches": []},
        "not_ready_reasons": [],
        "notes": [],
    }


def _write_tracker_stand_in(repo_root, log_path):
    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "REPORT = " + repr(_report()) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False,\n"
        "                    rerun=None):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as handle:\n"
        "        handle.write('check_readiness\\n')\n"
        "    import copy\n"
        "    return copy.deepcopy(REPORT)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


def _build_repo(repo_root, log_path):
    repo_root.mkdir(parents=True, exist_ok=True)
    _git(repo_root, "init", "-b", "main")
    specs_dir = repo_root / "specs" / "components" / "foo"
    specs_dir.mkdir(parents=True, exist_ok=True)
    (specs_dir / "notes.md").write_text("original\n", encoding="utf-8")
    _write_tracker_stand_in(repo_root, log_path)
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")
    _git(repo_root, "checkout", "-b", "work")
    (specs_dir / "notes.md").write_text("original\nchanged\n", encoding="utf-8")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "change")


def test_ac_packet_003_regenerated_components_are_report_component_keys(tmp_path):
    repo_root = tmp_path / "repo"
    log_path = tmp_path / "tracker_calls.log"
    _build_repo(repo_root, log_path)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    assert log_path.is_file(), "provenance-tracker stand-in was never called"
    assert "check_readiness" in log_path.read_text(encoding="utf-8")

    regenerated = list(field(packet, "regenerated_components"))
    assert sorted(regenerated) == ["comp-bar", "comp-foo"]
    assert len(regenerated) == 2
    assert regenerated == ["comp-foo", "comp-bar"]