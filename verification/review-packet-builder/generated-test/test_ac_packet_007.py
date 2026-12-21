# hotdocs-criterion: sha256:1466dbbb8f30112dfdb41a85688723acd9db5482684a92ed79102da196fd75b5
import os
import re
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo, *args):
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = "Test"
    env["GIT_AUTHOR_EMAIL"] = "test@example.com"
    env["GIT_COMMITTER_NAME"] = "Test"
    env["GIT_COMMITTER_EMAIL"] = "test@example.com"
    return subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "user.name=Test",
         "-c", "user.email=test@example.com", *args],
        cwd=str(repo), check=True, capture_output=True, text=True, env=env,
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _commit(repo, message):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)


def _component_md(slug, sealed_line, body="Fixture component."):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: " + slug.capitalize() + " fixture",
        "status: draft",
        "owners: [fixture-team]",
        "source_path: legacy/" + slug + "/",
    ]
    if sealed_line is not None:
        lines.append(sealed_line)
    lines += ["---", "", "# " + slug.capitalize(), "", body, ""]
    return "\n".join(lines)


def _write_units(repo, slug):
    upper = slug.upper()
    rid = "R-" + upper + "-001"
    acid = "AC-" + upper + "-001"
    base = repo / "specs" / "components" / slug
    _write(base / "requirements" / (rid + ".md"),
           "# " + rid + "\n\n**" + rid + "** — The component MUST work.\n")
    _write(base / "acceptance" / (acid + ".md"),
           "# " + acid + "\n\nCovers: " + rid + "\nKind: llm-judge\n\nIt works.\n")


def _verification_report(component_id):
    upper = component_id[len("comp-"):].upper()
    return {
        "component_id": component_id,
        "criteria": [
            {"id": "AC-" + upper + "-001", "covers": "R-" + upper + "-001",
             "kind": "llm-judge", "result": "pass", "rationale": "ok"},
        ],
        "requirement_results": {"R-" + upper + "-001": "pass"},
        "interface_drift": False,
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


def _secret_scan():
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


def _provenance_check_result(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _verification_report(component_id),
        "license_scan": {"blocked": False, "matches": [], "gate_version": "license_scanner@1.0.0",
                         "notified": False, "notification_delivery_error": None, "cache_hit": False},
        "secret_scan": _secret_scan(),
        "environment_changes": [],
    }


def _write_tracker(repo, component_ids):
    report = {
        "scope": "blast-radius",
        "ready": True,
        "components": {cid: _provenance_check_result(cid) for cid in component_ids},
        "capabilities": {},
        "secret_scan": _secret_scan(),
        "not_ready_reasons": [],
    }
    source = (
        "import copy\n\n"
        "REPORT = " + repr(report) + "\n\n\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    return copy.deepcopy(REPORT)\n\n\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    _write(repo / "gen" / "provenance-tracker" / "provenance_tracker.py", source)


def _init_repo(repo):
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "symbolic-ref", "HEAD", "refs/heads/main")


def _build_sealed_only_repo(tmp_path):
    repo = tmp_path / "repo-sealed"
    _init_repo(repo)
    _write_tracker(repo, ["comp-foo"])
    _write_units(repo, "foo")
    _write(repo / "specs" / "components" / "foo" / "component.md", _component_md("foo", None))
    _commit(repo, "Add foo unsealed")
    _git(repo, "checkout", "-q", "-b", "feature")
    _write(repo / "specs" / "components" / "foo" / "component.md", _component_md("foo", "sealed: true"))
    _commit(repo, "Seal foo")
    return repo


def test_sealed_transition_listed_in_exemption_changes(tmp_path):
    repo = _build_sealed_only_repo(tmp_path)
    packet = review_packet_builder.build_review_packet(["comp-foo"], repo)
    exemption = field(packet, "exemption_changes")
    sealed = list(field(exemption, "sealed"))
    assert "comp-foo" in sealed


def _exemption_section(text):
    lines = text.splitlines()
    start = None
    level = None
    for i, line in enumerate(lines):
        if "exemption changes" in line.lower():
            start = i
            stripped = line.lstrip()
            m = re.match(r"^(#+)\s", stripped)
            level = len(m.group(1)) if m else None
            break
    assert start is not None, "no Exemption Changes section in markdown:\n" + text
    end = len(lines)
    for j in range(start + 1, len(lines)):
        m = re.match(r"^(#+)\s", lines[j].lstrip())
        if m and (level is None or len(m.group(1)) <= level):
            end = j
            break
    return "\n".join(lines[start + 1:end])


def test_markdown_lists_sealed_under_sealed_and_pinned_empty(tmp_path, capsys):
    repo = _build_sealed_only_repo(tmp_path)
    code = review_packet_builder.main(
        ["review-packet", "build", "--changed=comp-foo", "--repo-root=" + str(repo)]
    )
    out = capsys.readouterr().out
    assert code == 0
    section = _exemption_section(out)
    sealed_m = re.search(r"\bsealed\b", section, re.IGNORECASE)
    pinned_m = re.search(r"pinned[ _]overrides", section, re.IGNORECASE)
    assert sealed_m is not None, section
    assert pinned_m is not None, section
    s_idx = sealed_m.start()
    p_idx = pinned_m.start()
    if s_idx < p_idx:
        sealed_seg = section[s_idx:p_idx]
        pinned_seg = section[p_idx:]
    else:
        pinned_seg = section[p_idx:s_idx]
        sealed_seg = section[s_idx:]
    assert "comp-foo" in sealed_seg, section
    assert "comp-foo" not in pinned_seg, section


def test_non_transitions_and_deleted_override_not_listed(tmp_path):
    repo = tmp_path / "repo-nontransition"
    _init_repo(repo)
    _write_tracker(repo, ["comp-bar", "comp-baz"])
    _write_units(repo, "bar")
    _write_units(repo, "baz")
    _write(repo / "specs" / "components" / "bar" / "component.md",
           _component_md("bar", "sealed: true"))
    _write(repo / "specs" / "components" / "baz" / "component.md",
           _component_md("baz", None))
    _write(repo / "gen" / "comp-old" / ".overrides.json", '{"pinned": ["old.py"]}\n')
    _commit(repo, "Initial fixture")

    _git(repo, "checkout", "-q", "-b", "feature")
    _write(repo / "specs" / "components" / "bar" / "component.md",
           _component_md("bar", "sealed: true", body="Edited fixture component."))
    _commit(repo, "Edit bar, still sealed")
    _write(repo / "specs" / "components" / "baz" / "component.md",
           _component_md("baz", "sealed: false"))
    _commit(repo, "Mark baz sealed: false")
    (repo / "gen" / "comp-old" / ".overrides.json").unlink()
    _commit(repo, "Delete comp-old overrides")

    packet = review_packet_builder.build_review_packet(["comp-bar", "comp-baz"], repo)
    exemption = field(packet, "exemption_changes")
    sealed = list(field(exemption, "sealed"))
    pinned = list(field(exemption, "pinned_overrides"))
    assert "comp-bar" not in sealed
    assert "comp-baz" not in sealed
    assert "comp-old" not in pinned
    assert "comp-comp-old" not in pinned