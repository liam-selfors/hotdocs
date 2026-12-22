# hotdocs-criterion: sha256:1466dbbb8f30112dfdb41a85688723acd9db5482684a92ed79102da196fd75b5
import os
import re
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GIT_ENV = dict(os.environ)
GIT_ENV.update(
    {
        "GIT_AUTHOR_NAME": "Test Author",
        "GIT_AUTHOR_EMAIL": "author@example.invalid",
        "GIT_COMMITTER_NAME": "Test Author",
        "GIT_COMMITTER_EMAIL": "author@example.invalid",
    }
)


def git(repo, *args):
    return subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"] + list(args),
        cwd=str(repo),
        check=True,
        capture_output=True,
        text=True,
        env=GIT_ENV,
    )


def commit(repo, message):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(component_id, title, sealed_line, body):
    text = "---\n"
    text += "id: " + component_id + "\n"
    text += "title: " + title + "\n"
    text += "status: draft\n"
    text += "owners: [team-a]\n"
    if sealed_line is not None:
        text += sealed_line + "\n"
        if sealed_line.strip() == "sealed: true":
            text += "source_path: legacy/" + component_id[len("comp-"):] + "/\n"
    text += "---\n\n"
    text += "# " + title + "\n\n"
    text += body + "\n"
    return text


def write_unit_files(repo, slug, prefix):
    rid = "R-" + prefix + "-001"
    acid = "AC-" + prefix + "-001"
    base = repo / "specs" / "components" / slug
    write(
        base / "requirements" / (rid + ".md"),
        "# " + rid + "\n\n**" + rid + "** — The component MUST work.\n",
    )
    write(
        base / "acceptance" / (acid + ".md"),
        "# " + acid + "\n\nCovers: " + rid + "\nKind: llm-judge\n\nThe component works.\n",
    )


def verification_report(component_id, prefix):
    rid = "R-" + prefix + "-001"
    acid = "AC-" + prefix + "-001"
    return {
        "component_id": component_id,
        "criteria": [
            {"id": acid, "covers": rid, "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {rid: "pass"},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": None,
        "mutation_error": None,
        "mutation_threshold": None,
        "mutation_mutants": None,
        "mutation_killed": None,
        "mutation_survivors": [],
        "assets": [],
        "drivers": [],
        "overall": "pass",
    }


def secret_scan_result():
    return {
        "scope": "full",
        "gate_version": "secret_scanner@4.0.0+detect-secrets.1.5.0",
        "flagged": False,
        "matches": [],
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def provenance_check_result(component_id, prefix):
    return {
        "hit": True,
        "reason": None,
        "verification_report": verification_report(component_id, prefix),
        "license_scan": {"blocked": False, "matches": []},
        "secret_scan": secret_scan_result(),
        "environment_changes": [],
    }


def write_tracker_stand_in(repo, components):
    report = {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            cid: provenance_check_result(cid, prefix) for cid, prefix in components
        },
        "capabilities": {},
        "secret_scan": secret_scan_result(),
        "not_ready_reasons": [],
    }
    source = ""
    source += "REPORT = " + repr(report) + "\n\n\n"
    source += "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
    source += "                    *, rerun_on_env_drift=False, rerun=None):\n"
    source += "    import copy\n"
    source += "    result = copy.deepcopy(REPORT)\n"
    source += "    if changed_ids is None:\n"
    source += "        result['scope'] = 'whole-corpus'\n"
    source += "    return result\n\n\n"
    source += "def last_requirement_failures(component_id, repo_root):\n"
    source += "    return []\n"
    write(repo / "gen" / "provenance-tracker" / "provenance_tracker.py", source)


def init_repo(repo):
    repo.mkdir(parents=True, exist_ok=True)
    git(repo, "init", "-q")
    git(repo, "symbolic-ref", "HEAD", "refs/heads/main")


def build_sealed_only_repo(repo):
    """Main holds an unrelated base commit; the feature branch first commits
    specs/components/foo/component.md without sealed, then a second commit
    changes it to sealed: true. No .overrides.json anywhere."""
    init_repo(repo)
    write(repo / "README.md", "# fixture\n")
    write_tracker_stand_in(repo, [("comp-foo", "FOO")])
    commit(repo, "base")
    git(repo, "checkout", "-q", "-b", "feature")

    write(
        repo / "specs" / "components" / "foo" / "component.md",
        component_md("comp-foo", "Foo", None, "Foo does things."),
    )
    write_unit_files(repo, "foo", "FOO")
    commit(repo, "add foo unsealed")

    write(
        repo / "specs" / "components" / "foo" / "component.md",
        component_md("comp-foo", "Foo", "sealed: true", "Foo does things."),
    )
    commit(repo, "seal foo")


def test_sealed_transition_appears_in_exemption_changes(tmp_path):
    repo = tmp_path / "repo"
    build_sealed_only_repo(repo)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo)

    exemption_changes = field(packet, "exemption_changes")
    sealed = list(field(exemption_changes, "sealed"))
    pinned = list(field(exemption_changes, "pinned_overrides"))
    assert "comp-foo" in sealed, sealed
    assert "comp-foo" not in pinned, pinned


def _exemption_section(markdown):
    lines = markdown.splitlines()
    start = None
    level = None
    for i, line in enumerate(lines):
        m = re.match(r"^(#+)\s*(.*)$", line.strip())
        if m and "exemption changes" in m.group(2).lower():
            start = i
            level = len(m.group(1))
            break
    assert start is not None, "no Exemption Changes heading in:\n" + markdown
    section = []
    for line in lines[start + 1:]:
        m = re.match(r"^(#+)\s", line.strip())
        if m and len(m.group(1)) <= level:
            break
        section.append(line)
    return "\n".join(section)


def _split_sealed_and_pinned(section):
    lower = section.lower()
    pinned_idx = lower.find("pinned overrides")
    if pinned_idx == -1:
        pinned_idx = lower.find("pinned")
    assert pinned_idx != -1, "no Pinned Overrides label in section:\n" + section
    sealed_idx = -1
    for m in re.finditer(r"sealed", lower):
        if pinned_idx <= m.start() < pinned_idx + len("pinned overrides"):
            continue
        sealed_idx = m.start()
        break
    assert sealed_idx != -1, "no Sealed label in section:\n" + section

    def segment(begin, other):
        # A label's segment runs to the other label (if it follows) or the
        # next heading, else to the end of the section.
        end = len(section)
        if other > begin:
            end = other
        rest = section[begin:end]
        rest_lines = rest.splitlines()
        kept = [rest_lines[0]] if rest_lines else []
        for line in rest_lines[1:]:
            if re.match(r"^#+\s", line.strip()):
                break
            kept.append(line)
        return "\n".join(kept)

    return segment(sealed_idx, pinned_idx), segment(pinned_idx, sealed_idx)


def test_markdown_lists_sealed_component_and_empty_pinned_overrides(tmp_path, capsys):
    repo = tmp_path / "repo"
    build_sealed_only_repo(repo)

    code = review_packet_builder.main(
        ["review-packet", "build", "--changed=comp-foo", "--repo-root=" + str(repo)]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err
    markdown = captured.out

    section = _exemption_section(markdown)
    sealed_text, pinned_text = _split_sealed_and_pinned(section)

    assert "comp-foo" in sealed_text, "Sealed part:\n" + sealed_text
    assert "comp-foo" not in pinned_text, "Pinned Overrides part:\n" + pinned_text
    assert "comp-" not in pinned_text, "Pinned Overrides part:\n" + pinned_text
    assert sealed_text.strip() != pinned_text.strip()


def test_no_false_sealed_or_pinned_entries(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)

    write(repo / "README.md", "# fixture\n")
    write_tracker_stand_in(
        repo, [("comp-alpha", "ALPHA"), ("comp-beta", "BETA")]
    )
    # Override file present at the PR diff-base (main), deleted in this PR.
    write(repo / "gen" / "old" / ".overrides.json", '{"files": ["old.py"]}\n')
    commit(repo, "base")
    git(repo, "checkout", "-q", "-b", "feature")

    # alpha: sealed from birth, later edited while still sealed.
    write(
        repo / "specs" / "components" / "alpha" / "component.md",
        component_md("comp-alpha", "Alpha", "sealed: true", "Alpha does things."),
    )
    write_unit_files(repo, "alpha", "ALPHA")
    # beta: first committed with no sealed line.
    write(
        repo / "specs" / "components" / "beta" / "component.md",
        component_md("comp-beta", "Beta", None, "Beta does things."),
    )
    write_unit_files(repo, "beta", "BETA")
    commit(repo, "add alpha and beta")

    write(
        repo / "specs" / "components" / "alpha" / "component.md",
        component_md("comp-alpha", "Alpha", "sealed: true", "Alpha does more things."),
    )
    commit(repo, "edit alpha")

    write(
        repo / "specs" / "components" / "beta" / "component.md",
        component_md("comp-beta", "Beta", "sealed: false", "Beta does things."),
    )
    commit(repo, "beta sealed false")

    (repo / "gen" / "old" / ".overrides.json").unlink()
    commit(repo, "delete old overrides")

    packet = review_packet_builder.build_review_packet(
        ["comp-alpha", "comp-beta"], repo
    )

    exemption_changes = field(packet, "exemption_changes")
    sealed = list(field(exemption_changes, "sealed"))
    pinned = list(field(exemption_changes, "pinned_overrides"))

    assert "comp-alpha" not in sealed, sealed
    assert "comp-beta" not in sealed, sealed
    assert "comp-old" not in pinned, pinned
    assert "old" not in pinned, pinned