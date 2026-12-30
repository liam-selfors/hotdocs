# hotdocs-criterion: sha256:bdb84a0442d2385fe352ac56435a0d5f3344989709a2196d1e7378b81c47d747
"""AC-PACKET-002: a PR adding one new requirement R-FOO-002 lists it in
changed_requirements (R-PACKET-002)."""

import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


PLAIN_REPORT = {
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


def git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
         "-c", "commit.gpgsign=false", *args],
        cwd=str(repo_root), check=True, capture_output=True, text=True,
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_tracker_stand_in(repo_root):
    source = (
        "REPORT = " + repr(PLAIN_REPORT) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    import copy\n"
        "    return copy.deepcopy(REPORT)\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    write(repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py", source)


def build_repo(repo_root):
    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo_root), check=True,
                   capture_output=True, text=True)
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-foo]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n",
    )
    write(comp / "requirements" / "R-FOO-001.md",
          "# R-FOO-001\n\n**R-FOO-001** — Foo MUST do one thing.\n")
    write(comp / "acceptance" / "AC-FOO-001.md",
          "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: llm-judge\n\nFoo does one thing.\n")
    write_tracker_stand_in(repo_root)
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "initial")

    git(repo_root, "checkout", "-b", "work")
    write(comp / "requirements" / "R-FOO-002.md",
          "# R-FOO-002\n\n**R-FOO-002** — Foo MUST do a second thing.\n")
    write(comp / "acceptance" / "AC-FOO-002.md",
          "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: llm-judge\n\nFoo does a second thing.\n")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "add R-FOO-002")


def test_ac_packet_002_new_requirement_listed_in_changed_requirements(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_repo(repo_root)

    changed_ids = ["comp-foo", "R-FOO-002", "AC-FOO-002"]
    packet = review_packet_builder.build_review_packet(changed_ids, repo_root)

    changed_requirements = field(packet, "changed_requirements")
    assert "R-FOO-002" in list(changed_requirements)