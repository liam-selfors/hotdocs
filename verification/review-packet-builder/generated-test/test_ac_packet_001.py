# hotdocs-criterion: sha256:f44c39a396676155d4b4b28bc7dc7f81808b20be6eb765f987311a92484220ba
import os
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo_root, *args):
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = "Test Author"
    env["GIT_AUTHOR_EMAIL"] = "test@example.invalid"
    env["GIT_COMMITTER_NAME"] = "Test Author"
    env["GIT_COMMITTER_EMAIL"] = "test@example.invalid"
    result = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false"] + list(args),
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ORIGINAL_LINE = "Foo does the original thing for the review packet fixture."
CHANGED_LINE = "Foo does the revised thing, marker zq7xv for the review packet fixture."


def component_md(purpose_line):
    return (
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
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        + purpose_line
        + "\n"
    )


def verification_report():
    return {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"},
        ],
        "requirement_results": {"R-FOO-001": "pass"},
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


def verify_report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": verification_report(),
                "license_scan": {"blocked": False, "matches": []},
                "secret_scan": secret_scan_result(),
                "environment_changes": [],
            }
        },
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [],
    }


def write_stand_in(repo_root):
    source = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False):\n"
        "    return " + repr(verify_report()) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    write(repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py", source)


def build_fixture(repo_root):
    git(repo_root, "init")
    git(repo_root, "symbolic-ref", "HEAD", "refs/heads/main")

    comp_dir = repo_root / "specs" / "components" / "foo"
    write(comp_dir / "component.md", component_md(ORIGINAL_LINE))
    write(
        comp_dir / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST do the thing.\n",
    )
    write(
        comp_dir / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen it does the thing\n```\n",
    )
    write_stand_in(repo_root)

    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "Initial corpus")

    git(repo_root, "checkout", "-b", "feature-foo")
    write(comp_dir / "component.md", component_md(CHANGED_LINE))
    git(repo_root, "add", "-A")
    git(repo_root, "commit", "-m", "Change comp-foo's component.md")

    status = git(repo_root, "status", "--porcelain")
    assert status.strip() == ""


def test_ac_packet_001_spec_diff_contains_actual_component_md_diff(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    spec_diff = field(packet, "spec_diff")
    assert isinstance(spec_diff, str)
    assert spec_diff.strip() != ""
    assert "specs/components/foo/component.md" in spec_diff
    assert ("+" + CHANGED_LINE) in spec_diff
    assert ("-" + ORIGINAL_LINE) in spec_diff