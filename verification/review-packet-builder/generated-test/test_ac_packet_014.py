# hotdocs-criterion: sha256:73c634c39189c293df6ff8d5846f6996f17772252c775b47d88c412b116b4f1e
import subprocess
from pathlib import Path

import review_packet_builder


ADDED_SPEC_LINE = "Added by this PR: the widget must sparkle on every render."
RESIDUAL_MESSAGE = "mutation_score 0.9 < 1.0 despite overall=pass"


def git(repo_root, *args):
    subprocess.run(
        ["git", "-c", "user.name=Test Runner", "-c", "user.email=test@example.com"]
        + list(args),
        cwd=str(repo_root),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def make_v(component_id, mutation_score=1.0):
    killed = 10 if mutation_score == 1.0 else 9
    survivors = [] if mutation_score == 1.0 else ["foo.py:1: a < b -> a >= b"]
    return {
        "component_id": component_id,
        "criteria": [],
        "requirement_results": {},
        "interface_drift": False,
        "interface_drift_findings": [],
        "mutation_score": mutation_score,
        "mutation_error": None,
        "mutation_threshold": 0.8,
        "mutation_mutants": 10,
        "mutation_killed": killed,
        "mutation_survivors": survivors,
        "assets": [],
        "drivers": [],
        "containment": "contained by the caller",
        "overall": "pass",
    }


def make_l(component_id, blocked=False):
    if blocked:
        return {
            "component_id": component_id,
            "gate_version": "ls@1",
            "evaluated": True,
            "reason": None,
            "similarity_score": None,
            "block_threshold": None,
            "blocked": True,
            "matches": [
                {
                    "reference_id": "ref-123",
                    "license_family": "gpl-3.0",
                    "risk_tier": "high",
                    "score": 0.9,
                }
            ],
            "notified": False,
            "notification_delivery_error": None,
            "cache_hit": False,
        }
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


def make_s(flagged=False):
    matches = []
    if flagged:
        matches = [
            {"rule_id": "AWS Access Key", "risk_tier": "high", "file": "a/b.py", "line": 3}
        ]
    return {
        "scope": "full",
        "gate_version": "ss@1",
        "flagged": flagged,
        "matches": matches,
        "allowed": [],
        "digests": [],
        "unused_allowlist_entries": [],
        "notified": False,
        "notification_delivery_error": None,
        "cache_hit": False,
    }


def make_hit(component_id, mutation_score=1.0, license_blocked=False):
    return {
        "hit": True,
        "reason": None,
        "verification_report": make_v(component_id, mutation_score),
        "license_scan": make_l(component_id, license_blocked),
        "secret_scan": make_s(False),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def write_stand_in(repo_root, report):
    path = Path(repo_root) / "gen" / "provenance-tracker" / "provenance_tracker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    source = (
        "REPORT = " + repr(report) + "\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False, rerun=None):\n"
        "    return REPORT\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    path.write_text(source, encoding="utf-8")


def section(text, heading):
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.rstrip() == heading:
            start = i
            break
    assert start is not None, "heading " + repr(heading) + " not found in:\n" + text
    body = []
    for line in lines[start + 1:]:
        if line.startswith("## ") or line.startswith("### "):
            break
        if line.strip() == "":
            continue
        body.append(line)
    return body


def entries(body):
    return [line for line in body if line.startswith("- ")]


def component_md(component_id, title, sealed):
    text = (
        "---\n"
        "id: " + component_id + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
    )
    if sealed:
        text += "sealed: true\n" + "source_path: legacy/sealme/\n"
    text += "---\n\n# " + title + "\n\nA fixture component.\n"
    return text


def test_markdown_renders_real_content_for_every_section(tmp_path, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")

    report = {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": make_hit("comp-foo", mutation_score=0.9, license_blocked=True)
        },
        "capabilities": {
            "P-ZERO-EDIT": {
                "capability_scenario_report": {
                    "P-ZERO-EDIT": {"overall": "pass", "scenarios": []}
                },
                "hit": True,
                "reason": None,
                "environment_changes": [],
            }
        },
        "secret_scan": make_s(True),
        "not_ready_reasons": [],
        "notes": [],
    }
    write_stand_in(repo, report)

    comp_path = repo / "specs" / "components" / "sealme" / "component.md"
    comp_path.parent.mkdir(parents=True, exist_ok=True)
    comp_path.write_text(component_md("comp-sealme", "Seal Me", sealed=False), encoding="utf-8")
    notes_path = repo / "specs" / "notes" / "change.md"
    notes_path.parent.mkdir(parents=True, exist_ok=True)
    notes_path.write_text("# Notes\n\nAn existing line.\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "base")

    git(repo, "checkout", "-b", "work")
    comp_path.write_text(component_md("comp-sealme", "Seal Me", sealed=True), encoding="utf-8")
    notes_path.write_text(
        "# Notes\n\nAn existing line.\n" + ADDED_SPEC_LINE + "\n", encoding="utf-8"
    )
    overrides = repo / "gen" / "pinme" / ".overrides.json"
    overrides.parent.mkdir(parents=True, exist_ok=True)
    overrides.write_text("{}", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "pr changes")

    capsys.readouterr()
    rc = review_packet_builder.main(
        ["review-packet", "build", "--changed=R-FOO-001", "--repo-root=" + str(repo)]
    )
    out = capsys.readouterr().out
    assert rc == 0, out

    license_entries = entries(section(out, "### License Scan"))
    assert license_entries, out
    assert any("ref-123" in line for line in license_entries), out

    secret_entries = entries(section(out, "### Secret Scan"))
    assert secret_entries, out
    assert any("a/b.py" in line for line in secret_entries), out

    assert RESIDUAL_MESSAGE in out

    cap_entries = entries(section(out, "## Capability Scenarios"))
    assert any(line.startswith("- P-ZERO-EDIT") for line in cap_entries), out

    exemption = section(out, "## Exemption Changes")
    sealed_lines = [line for line in exemption if line.startswith("**Sealed:**")]
    pinned_lines = [line for line in exemption if line.startswith("**Pinned Overrides:**")]
    assert len(sealed_lines) >= 1, out
    assert len(pinned_lines) >= 1, out
    assert "comp-sealme" in sealed_lines[0], out
    assert "comp-pinme" in pinned_lines[0], out

    assert ADDED_SPEC_LINE in out
    assert "R-FOO-001" in out

    vr_body = section(out, "## Verification Results")
    assert not any(line.startswith("### ") for line in vr_body)
    assert any(line.startswith("- comp-foo") for line in entries(vr_body)), out

    hit_entries = entries(section(out, "## Provenance Hit Status"))
    assert any(line.strip() == "- comp-foo: hit=true" for line in hit_entries), out


def test_markdown_clean_sections_render_placeholders(tmp_path, capsys):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")

    report = {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-foo": make_hit("comp-foo")},
        "capabilities": {},
        "secret_scan": make_s(False),
        "not_ready_reasons": [],
        "notes": [],
    }
    write_stand_in(repo, report)
    readme = repo / "specs" / "README.md"
    readme.parent.mkdir(parents=True, exist_ok=True)
    readme.write_text("# Specs\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "base")

    capsys.readouterr()
    rc = review_packet_builder.main(
        ["review-packet", "build", "--changed=R-FOO-001", "--repo-root=" + str(repo)]
    )
    out = capsys.readouterr().out
    assert rc == 0, out

    for heading in ("### License Scan", "### Secret Scan", "## Capability Scenarios"):
        body = section(out, heading)
        assert len(body) >= 1, heading + " has no line:\n" + out
        assert entries(body) == [], heading + " has entry lines:\n" + out

    vr_body = section(out, "## Verification Results")
    assert any(line.startswith("- comp-foo") for line in entries(vr_body)), out