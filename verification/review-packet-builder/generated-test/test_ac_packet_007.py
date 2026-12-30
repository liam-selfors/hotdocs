# hotdocs-criterion: sha256:17712d1b62884a04a11a0d2873c267c74a04d87a71afb89d4f5cadf229489d2e
import os
import subprocess
from pathlib import Path

import review_packet_builder


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


# ---------------------------------------------------------------------------
# Stand-in values (stand-in-shapes.md)
# ---------------------------------------------------------------------------

def _v(component_id):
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


def _l(component_id):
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


def _s():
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


def _hit(component_id):
    return {
        "hit": True,
        "reason": None,
        "verification_report": _v(component_id),
        "license_scan": _l(component_id),
        "secret_scan": _s(),
        "environment_changes": [],
        "environment_error": None,
        "code_changes": [],
        "notes": [],
    }


def _plain_report():
    return {
        "scope": "blast-radius",
        "ready": True,
        "components": {"comp-foo": _hit("comp-foo")},
        "capabilities": {},
        "secret_scan": _s(),
        "not_ready_reasons": [],
        "notes": [],
    }


def _write_stand_in(repo_root):
    path = repo_root / "gen" / "provenance-tracker" / "provenance_tracker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    src = (
        "def check_readiness(repo_root, changed_ids=None, model=None, seed=0, llm_backend=None,\n"
        "                    *, rerun_on_env_drift=False, rerun=None):\n"
        "    return " + repr(_plain_report()) + "\n"
        "\n"
        "\n"
        "def last_requirement_failures(component_id, repo_root):\n"
        "    return []\n"
    )
    path.write_text(src, encoding="utf-8")


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------

class _Repo:
    def __init__(self, root):
        self.root = root
        self.n = 0
        root.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")

    def _env(self):
        env = dict(os.environ)
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
            env.pop(key, None)
        stamp = str(1767225600 + self.n * 60) + " +0000"
        env["GIT_AUTHOR_DATE"] = stamp
        env["GIT_COMMITTER_DATE"] = stamp
        return env

    def git(self, *args):
        cmd = [
            "git",
            "-c", "user.name=Test User",
            "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false",
            "-c", "core.hooksPath=/dev/null",
        ] + list(args)
        return subprocess.run(
            cmd, cwd=str(self.root), check=True, capture_output=True,
            text=True, env=self._env(),
        )

    def commit(self, message):
        self.n += 1
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)


def _component_md(slug, title, sealed, body="Body text.\n"):
    lines = [
        "---",
        "id: comp-" + slug,
        "title: " + title,
        "status: draft",
        "owners: [pipeline-team]",
        "source_path: legacy/" + slug + "/",
    ]
    if sealed is True:
        lines.append("sealed: true")
    elif sealed is False:
        lines.append("sealed: false")
    lines.append("---")
    lines.append("")
    lines.append("# " + title)
    lines.append("")
    return "\n".join(lines) + "\n" + body


def _write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_sealed_only_repo(tmp_path):
    root = tmp_path / "repo"
    repo = _Repo(root)
    _write_stand_in(root)
    _write(root, "specs/components/foo/component.md", _component_md("foo", "Foo", None))
    repo.commit("base: foo unsealed")
    repo.git("checkout", "-q", "-b", "work")
    _write(root, "specs/components/foo/component.md", _component_md("foo", "Foo", True))
    repo.commit("seal foo")
    return root


def _section(output, heading):
    lines = output.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.rstrip() == heading:
            start = i
            break
    assert start is not None, "heading " + repr(heading) + " not found in output:\n" + output
    body = []
    for line in lines[start + 1:]:
        if line.startswith("## ") or line.startswith("### "):
            break
        body.append(line)
    return body


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_sealed_transition_appears_in_exemption_changes(tmp_path):
    root = _build_sealed_only_repo(tmp_path)

    packet = review_packet_builder.build_review_packet(["comp-foo"], root)

    exemption = field(packet, "exemption_changes")
    sealed = list(field(exemption, "sealed"))
    assert "comp-foo" in sealed


def test_sealed_only_pr_markdown_distinguishes_sealed_and_pinned(tmp_path, capsys):
    root = _build_sealed_only_repo(tmp_path)

    rc = review_packet_builder.main(
        ["review-packet", "build", "--changed=comp-foo", "--repo-root=" + str(root)]
    )
    captured = capsys.readouterr()
    assert rc == 0, captured.err

    body = _section(captured.out, "## Exemption Changes")
    sealed_lines = [line for line in body if line.startswith("**Sealed:**")]
    pinned_lines = [line for line in body if line.startswith("**Pinned Overrides:**")]

    assert sealed_lines, "no **Sealed:** line in section: " + repr(body)
    assert pinned_lines, "no **Pinned Overrides:** line in section: " + repr(body)
    assert any("comp-foo" in line for line in sealed_lines), repr(sealed_lines)
    for line in pinned_lines:
        assert "comp-" not in line, repr(line)


def test_non_transitions_and_deleted_override_are_excluded(tmp_path):
    root = tmp_path / "repo"
    repo = _Repo(root)
    _write_stand_in(root)
    _write(root, "specs/components/born/component.md", _component_md("born", "Born", True))
    _write(root, "specs/components/flip/component.md", _component_md("flip", "Flip", None))
    _write(root, "gen/old/.overrides.json", "{}\n")
    repo.commit("base: born sealed, flip unsealed, old override")

    repo.git("checkout", "-q", "-b", "work")
    _write(
        root, "specs/components/born/component.md",
        _component_md("born", "Born", True, body="Edited body text, still sealed.\n"),
    )
    repo.commit("edit born, still sealed")
    _write(root, "specs/components/flip/component.md", _component_md("flip", "Flip", False))
    repo.commit("flip gets sealed: false")
    (root / "gen" / "old" / ".overrides.json").unlink()
    repo.commit("delete old override")

    packet = review_packet_builder.build_review_packet(["comp-foo"], root)

    exemption = field(packet, "exemption_changes")
    sealed = list(field(exemption, "sealed"))
    pinned = list(field(exemption, "pinned_overrides"))

    assert "comp-born" not in sealed, repr(sealed)
    assert "comp-flip" not in sealed, repr(sealed)
    assert "comp-old" not in pinned, repr(pinned)