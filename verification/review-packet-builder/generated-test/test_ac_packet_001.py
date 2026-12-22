# hotdocs-criterion: sha256:f44c39a396676155d4b4b28bc7dc7f81808b20be6eb765f987311a92484220ba
import os
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = "Test Author"
    env["GIT_AUTHOR_EMAIL"] = "test@example.invalid"
    env["GIT_COMMITTER_NAME"] = "Test Author"
    env["GIT_COMMITTER_EMAIL"] = "test@example.invalid"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    result = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"] + list(args),
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, "git " + " ".join(args) + " failed: " + result.stderr
    return result.stdout.strip()


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


ORIGINAL_COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [team-a]\n"
    "depends_on: []\n"
    "sealed: true\n"
    "source_path: legacy/foo/\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Original body line describing foo.\n"
)

CHANGED_COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [team-a]\n"
    "depends_on: []\n"
    "sealed: true\n"
    "source_path: legacy/foo/\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Rewritten body line describing foo in this PR.\n"
    "\n"
    "A second paragraph added by this PR.\n"
)


def _verify_report():
    verification_report = {
        "component_id": "comp-foo",
        "criteria": [
            {"id": "AC-FOO-001", "covers": "R-FOO-001", "kind": "compiled", "result": "pass"}
        ],
        "requirement_results": {"R-FOO-001": "pass"},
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
    secret_scan = {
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
    license_scan = {"blocked": False, "findings": []}
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {
            "comp-foo": {
                "hit": True,
                "reason": None,
                "verification_report": verification_report,
                "license_scan": license_scan,
                "secret_scan": secret_scan,
                "environment_changes": [],
            }
        },
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [],
    }


def _write_tracker_stand_in(repo_root):
    source = (
        "REPORT = " + repr(_verify_report()) + "\n"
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
    _write(repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py", source)


def _build_fixture(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    _git(repo_root, "init", "-q", "-b", "main")

    comp_dir = repo_root / "specs" / "components" / "foo"
    _write(comp_dir / "component.md", ORIGINAL_COMPONENT_MD)
    _write(
        comp_dir / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST do the thing.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: compiled\n\n"
        "```gherkin\nGiven foo\nWhen it runs\nThen the thing happens\n```\n",
    )
    _write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Foo** — a thing.\n")
    _write_tracker_stand_in(repo_root)

    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "initial")
    main_sha = _git(repo_root, "rev-parse", "HEAD")
    # Make the default branch discoverable via origin/HEAD as well as the local main.
    _git(repo_root, "update-ref", "refs/remotes/origin/main", main_sha)
    _git(repo_root, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")

    # The PR: a feature branch changing exactly one component's component.md, committed.
    _git(repo_root, "checkout", "-q", "-b", "feature/change-foo")
    _write(comp_dir / "component.md", CHANGED_COMPONENT_MD)
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "change comp-foo spec")

    # Working tree is clean: a bare working-tree-vs-HEAD diff would be empty.
    assert _git(repo_root, "status", "--porcelain") == ""


def test_ac_packet_001_spec_diff_contains_component_md_diff(tmp_path):
    repo_root = tmp_path / "repo"
    _build_fixture(repo_root)

    packet = review_packet_builder.build_review_packet(["comp-foo"], repo_root)

    spec_diff = field(packet, "spec_diff")
    assert isinstance(spec_diff, str)
    assert spec_diff.strip() != ""

    # The diff names the changed file.
    assert "specs/components/foo/component.md" in spec_diff

    # The diff carries the actual removed and added lines of that file.
    assert "-Original body line describing foo." in spec_diff
    assert "+Rewritten body line describing foo in this PR." in spec_diff
    assert "+A second paragraph added by this PR." in spec_diff

    # Unchanged spec files are not part of the diff.
    assert "R-FOO-001.md" not in spec_diff
    assert "glossary.md" not in spec_diff