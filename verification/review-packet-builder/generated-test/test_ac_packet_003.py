# hotdocs-criterion: sha256:4b5c6d38df71f2f8e53ca5da9cfaf74da5dcaa1b3fc27960889b9466050f03b1
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"] + list(args),
        cwd=str(repo_root),
        check=True,
        capture_output=True,
    )


def _v(component_id):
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


def _l(component_id):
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


def _s():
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
        "verification_report": _v(component_id),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _write_tracker(repo_root, report):
    tracker_dir = repo_root / "gen" / "provenance-tracker"
    tracker_dir.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    return REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    (tracker_dir / "provenance_tracker.py").write_text(source, encoding="utf-8")


def test_ac_packet_003_regenerated_components_are_report_components(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _git(repo_root, "init", "-b", "main")

    report = {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": _hit("comp-foo"),
            "comp-bar": _hit("comp-bar"),
        },
        "capabilities": {},
        "secret_scan": _s(),
        "not_ready_reasons": [],
        "notes": [],
    }
    _write_tracker(repo_root, report)

    specs_dir = repo_root / "specs"
    specs_dir.mkdir(parents=True, exist_ok=True)
    (specs_dir / "README.md").write_text("# Specs\n", encoding="utf-8")

    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-m", "initial")

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    regenerated = list(field(packet, "regenerated_components"))
    assert regenerated == ["comp-foo", "comp-bar"]
    assert len(regenerated) == 2
    assert sorted(regenerated) == sorted(["comp-foo", "comp-bar"])