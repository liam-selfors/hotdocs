# hotdocs-criterion: sha256:8298ee9a832cea3dd62702b89c19a53575d334dd7cb2af097725a1c0b238565b
import subprocess
from pathlib import Path

import review_packet_builder


COMPONENT_REL = "specs/components/foo/component.md"

ORIGINAL_LINES = [
    "---",
    "id: comp-foo",
    "title: Foo",
    "status: draft",
    "owners: [pipeline-team]",
    "depends_on: []",
    "sealed: true",
    "source_path: legacy/foo/",
    "---",
    "",
    "# Foo",
    "",
    "## Purpose",
    "",
    "The original purpose of foo.",
    "",
]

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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo_root, *args):
    cmd = [
        "git",
        "-c", "user.name=Test User",
        "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgsign=false",
        "-C", str(repo_root),
    ] + list(args)
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0, (cmd, result.stdout, result.stderr)
    return result.stdout


def write_tracker_stand_in(repo_root):
    path = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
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
    path.write_text(source, encoding="utf-8")


def build_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    git(repo_root, "init", "-b", "main")

    component = repo_root / COMPONENT_REL
    component.parent.mkdir(parents=True, exist_ok=True)
    component.write_text("\n".join(ORIGINAL_LINES), encoding="utf-8")
    write_tracker_stand_in(repo_root)

    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "initial")

    git(repo_root, "checkout", "-b", "work")
    text = component.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text = text + "\n"
    text = text + "A changed purpose.\n"
    component.write_text(text, encoding="utf-8")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "change purpose")
    return repo_root


def test_ac_packet_001_spec_diff_is_merge_base_to_head(tmp_path):
    repo_root = build_repo(tmp_path)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)
    spec_diff = field(packet, "spec_diff")

    assert isinstance(spec_diff, str)
    lines = spec_diff.splitlines()

    assert "+A changed purpose." in lines, spec_diff
    assert COMPONENT_REL in spec_diff, spec_diff

    for original in ORIGINAL_LINES:
        if original == "":
            continue
        assert ("+" + original) not in lines, (original, spec_diff)