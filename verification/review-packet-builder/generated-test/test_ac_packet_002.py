# hotdocs-criterion: sha256:a0f00310ff0dea8295dba400c1c40dc42a935452cd488286ae6d0a03b239407a
import os
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _git(repo_root, *args):
    env = dict(os.environ)
    env["GIT_AUTHOR_NAME"] = "Test"
    env["GIT_AUTHOR_EMAIL"] = "test@example.invalid"
    env["GIT_COMMITTER_NAME"] = "Test"
    env["GIT_COMMITTER_EMAIL"] = "test@example.invalid"
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(repo_root),
        check=True,
        capture_output=True,
        env=env,
    )


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_component(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    _write(
        comp_dir / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [foo-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        comp_dir / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — Foo MUST do one thing.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n\nCovers: R-FOO-001\nKind: llm-judge\n\n"
        "Foo does one thing.\n",
    )
    _write(comp_dir / "constraints.md", "# Constraints\n\nNone.\n")


def _add_new_requirement(repo_root):
    comp_dir = repo_root / "specs" / "components" / "foo"
    _write(
        comp_dir / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** — Foo MUST do a second thing.\n",
    )
    _write(
        comp_dir / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n\nCovers: R-FOO-002\nKind: llm-judge\n\n"
        "Foo does a second thing.\n",
    )


def _write_tracker_stand_in(repo_root, log_path):
    report = {
        "scope": "blast-radius",
        "ready": True,
        "components": {},
        "capabilities": {},
        "secret_scan": None,
        "not_ready_reasons": [],
    }
    source = (
        "from pathlib import Path\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def _log(line):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
        "\n"
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0,\n"
        "                    llm_backend=None, *, rerun_on_env_drift=False):\n"
        "    _log('check_readiness')\n"
        "    return " + repr(report) + "\n"
        "\n"
        "\n"
        "def write_attempt_record(component_id, generation_result,\n"
        "                         verification_report, spec_bundle_hash, repo_root):\n"
        "    raise NotImplementedError('not used by this test')\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    _log('last_requirement_failures')\n"
        "    return []\n"
    )
    _write(
        repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py",
        source,
    )


def test_ac_packet_002_new_requirement_listed_in_changed_requirements(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "tracker-calls.log"

    _git(repo_root, "init", "-q")
    _git(repo_root, "symbolic-ref", "HEAD", "refs/heads/main")

    _write_component(repo_root)
    _write_tracker_stand_in(repo_root, log_path)
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "Initial fixture")

    # The PR: a branch adding one new requirement, R-FOO-002.
    _git(repo_root, "checkout", "-q", "-b", "pr-branch")
    _add_new_requirement(repo_root)
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "Add R-FOO-002")

    packet = review_packet_builder.build_review_packet(["R-FOO-002"], repo_root)

    changed_requirements = list(field(packet, "changed_requirements"))
    assert "R-FOO-002" in changed_requirements, changed_requirements