# hotdocs-criterion: sha256:e2e9327d5a987c262d45f2d8941910d6fbac927bd549d81057ba14b269ea5c17
"""AC-PACKET-007: a sealed transition or a new pinned override in this PR
appears as its own explicit exemption section, detected against each
component.md's own first commit, never a whole-file "exists at base" check.
"""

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
    cmd = [
        "git",
        "-c", "user.name=Packet Test",
        "-c", "user.email=packet-test@example.invalid",
        "-c", "commit.gpgsign=false",
        "-c", "init.defaultBranch=main",
    ] + list(args)
    result = subprocess.run(cmd, cwd=str(repo_root), capture_output=True, text=True)
    assert result.returncode == 0, "git " + " ".join(args) + " failed: " + result.stderr
    return result.stdout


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


def component_md(component_id, title, sealed_line):
    text = (
        "---\n"
        "id: " + component_id + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [team-a]\n"
    )
    if sealed_line is not None:
        text += sealed_line + "\n"
        text += "source_path: legacy/" + component_id[len("comp-"):] + "/\n"
    text += "---\n\n# " + title + "\n\nA fixture component.\n"
    return text


def init_repo(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    git(repo_root, "init", "-b", "main")
    write_tracker_stand_in(repo_root)


def build_sealed_only_pr(repo_root):
    init_repo(repo_root)
    md = repo_root / "specs" / "components" / "foo" / "component.md"
    write(md, component_md("comp-foo", "Foo", None))
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "foo, unsealed")
    git(repo_root, "checkout", "-b", "work")
    write(md, component_md("comp-foo", "Foo", "sealed: true"))
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "seal foo")


def exemption_section(output):
    lines = output.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.strip() == "## Exemption Changes":
            start = i
            break
    assert start is not None, "no '## Exemption Changes' section in:\n" + output
    section = []
    for line in lines[start + 1:]:
        if line.startswith("## ") or line.startswith("### "):
            break
        section.append(line)
    return section


def test_sealed_transition_is_listed(tmp_path):
    repo_root = tmp_path / "repo"
    build_sealed_only_pr(repo_root)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    exemption_changes = field(packet, "exemption_changes")
    sealed = list(field(exemption_changes, "sealed"))
    assert "comp-foo" in sealed


def test_markdown_renders_sealed_and_pinned_overrides_separately(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    build_sealed_only_pr(repo_root)
    capsys.readouterr()

    code = review_packet_builder.main(
        ["review-packet", "build", "--changed=comp-foo", "--repo-root=" + str(repo_root)]
    )
    out = capsys.readouterr().out
    assert code == 0

    section = exemption_section(out)
    sealed_lines = [l for l in section if l.strip().startswith("**Sealed:**")]
    pinned_lines = [l for l in section if l.strip().startswith("**Pinned Overrides:**")]
    assert sealed_lines, "no **Sealed:** line in section:\n" + "\n".join(section)
    assert pinned_lines, "no **Pinned Overrides:** line in section:\n" + "\n".join(section)
    assert any("comp-foo" in l for l in sealed_lines), "\n".join(section)
    assert all("comp-" not in l for l in pinned_lines), "\n".join(section)


def test_no_transition_and_deleted_override_are_not_listed(tmp_path):
    repo_root = tmp_path / "repo"
    init_repo(repo_root)

    alpha = repo_root / "specs" / "components" / "alpha" / "component.md"
    beta = repo_root / "specs" / "components" / "beta" / "component.md"
    overrides = repo_root / "gen" / "old" / ".overrides.json"

    write(alpha, component_md("comp-alpha", "Alpha", "sealed: true"))
    write(beta, component_md("comp-beta", "Beta", None))
    write(overrides, '{"pinned": ["old.py"]}\n')
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "alpha sealed from birth, beta unsealed, old override")

    git(repo_root, "checkout", "-b", "work")
    write(alpha, component_md("comp-alpha", "Alpha", "sealed: true") + "\nAn edit, still sealed.\n")
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "edit alpha, still sealed")

    write(beta, component_md("comp-beta", "Beta", "sealed: false"))
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "beta explicitly sealed: false")

    git(repo_root, "rm", "-q", str(overrides.relative_to(repo_root)))
    git(repo_root, "commit", "-m", "delete old override")

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    exemption_changes = field(packet, "exemption_changes")
    sealed = list(field(exemption_changes, "sealed"))
    pinned = list(field(exemption_changes, "pinned_overrides"))
    assert "comp-alpha" not in sealed
    assert "comp-beta" not in sealed
    assert "comp-old" not in pinned