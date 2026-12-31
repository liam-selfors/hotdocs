# hotdocs-criterion: sha256:62d8291da877ab815e668f715f597a96b258a764c726e632b654950d2580930c
import json
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo_root, *args):
    cmd = [
        "git",
        "-c", "user.name=Test Author",
        "-c", "user.email=test@example.com",
        "-c", "commit.gpgsign=false",
    ] + list(args)
    result = subprocess.run(
        cmd, cwd=str(repo_root), capture_output=True, text=True
    )
    assert result.returncode == 0, (
        "git " + " ".join(args) + " failed: " + result.stdout + result.stderr
    )
    return result.stdout


def verification_report(component_id):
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


def license_scan(component_id):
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


def secret_scan():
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


def hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": verification_report(component_id),
        "license_scan": license_scan(component_id),
        "secret_scan": secret_scan(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def plain_report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-foo": hit("comp-foo")},
        "capabilities": {},
        "secret_scan": secret_scan(),
        "not_ready_reasons": [],
        "notes": [],
    }


def write_tracker_stand_in(repo_root):
    path = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(plain_report()) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False,\n"
        "                    rerun=None):\n"
        "    return REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    path.write_text(source, encoding="utf-8")


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
    "depends_on: []\n"
    "sealed: true\n"
    "source_path: legacy/foo/\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Foo does foo things.\n"
)


def build_repo(repo_root):
    git(repo_root, "init", "-b", "main")

    foo_py = repo_root / "gen" / "foo" / "foo.py"
    foo_py.parent.mkdir(parents=True, exist_ok=True)
    foo_py.write_text("x = 1\n", encoding="utf-8")

    component_md = repo_root / "specs" / "components" / "foo" / "component.md"
    component_md.parent.mkdir(parents=True, exist_ok=True)
    component_md.write_text(COMPONENT_MD, encoding="utf-8")

    write_tracker_stand_in(repo_root)

    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "initial")

    git(repo_root, "checkout", "-b", "work")

    marker_lines = "".join(
        "MARKER_" + str(n) + " = " + str(n) + "\n" for n in range(1, 51)
    )
    foo_py.write_text(marker_lines, encoding="utf-8")
    component_md.write_text(
        COMPONENT_MD + "One more line about foo.\n", encoding="utf-8"
    )

    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "rewrite foo and touch its spec")


def test_ac_packet_010_packet_never_includes_generated_code_diff(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    spec_diff = field(packet, "spec_diff")
    assert isinstance(spec_diff, str)
    assert "specs/components/foo/component.md" in spec_diff

    if not isinstance(packet, dict) and hasattr(packet, "to_dict"):
        dumped = json.dumps(packet.to_dict(), default=str)
    else:
        dumped = json.dumps(packet, default=str)
    assert "MARKER_" not in dumped