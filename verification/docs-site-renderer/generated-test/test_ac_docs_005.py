# hotdocs-criterion: sha256:0c79962899bca2f16dd12e50898c48fc43f484875e9c730cd9e3a15a14c3f2e1
"""AC-DOCS-005: after a successful render, the rendered output directory is
absent from version control (R-DOCS-005: the rendered site is a CI build
artifact, never committed)."""

import importlib
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import docs_site_renderer


DEFAULT_OUT = Path("dist") / "docs-site"


def _main():
    main = getattr(docs_site_renderer, "main", None)
    if main is None:
        main = importlib.import_module("docs_site_renderer.cli").main
    return main


def _git_env():
    env = dict(os.environ)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_AUTHOR_NAME"] = "Test"
    env["GIT_AUTHOR_EMAIL"] = "test@example.invalid"
    env["GIT_COMMITTER_NAME"] = "Test"
    env["GIT_COMMITTER_EMAIL"] = "test@example.invalid"
    return env


def _git(repo, *args, check=True):
    result = subprocess.run(
        ["git", "-C", str(repo)] + list(args),
        capture_output=True,
        text=True,
        env=_git_env(),
    )
    if check:
        assert result.returncode == 0, (args, result.stdout, result.stderr)
    return result


def _corpus_graph():
    return {
        "nodes": {
            "P-ZERO-EDIT": {"type": "capability"},
            "comp-foo": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "ok",
                "sealed": False,
                "pinned_overrides": [],
                "owners": ["pipeline-team"],
                "documents": {
                    "component.md": "# Foo\n\nThe foo component.\n",
                    "requirements/R-FOO-001.md": "# R-FOO-001\n\nFoo MUST work.\n",
                },
            },
            "comp-bar": {
                "type": "component",
                "verification": None,
                "provenance": None,
                "size_status": "unknown",
                "sealed": False,
                "pinned_overrides": [],
                "owners": [],
                "documents": {},
            },
            "VAR-FOO-URL": {"type": "var"},
        },
        "edges": [
            {"from": "comp-foo", "to": "P-ZERO-EDIT", "kind": "realizes"},
            {"from": "comp-foo", "to": "VAR-FOO-URL", "kind": "uses_var"},
            {"from": "comp-foo", "to": "comp-bar", "kind": "depends_on"},
        ],
        "aggregates": {
            "orphan_capability_rate": 0.0,
            "orphan_component_rate": 0.0,
            "orphan_var_rate": 0.0,
        },
    }


def _under(paths, prefix):
    prefix = prefix.as_posix().rstrip("/") + "/"
    return [p for p in paths if p == prefix.rstrip("/") or p.startswith(prefix)]


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_rendered_output_is_not_committed_after_successful_render(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    (repo_root / "verification").mkdir(parents=True)
    (repo_root / "verification" / "corpus-graph.json").write_text(
        json.dumps(_corpus_graph(), sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    (repo_root / "README.md").write_text("# fixture\n", encoding="utf-8")

    _git(repo_root, "init", "-q")
    _git(repo_root, "add", "-A")
    _git(repo_root, "commit", "-q", "-m", "fixture")
    head_before = _git(repo_root, "rev-parse", "HEAD").stdout.strip()

    # Run from inside the repo so the default --out resolves under it
    # whether it is taken relative to the cwd or to --repo-root.
    monkeypatch.chdir(repo_root)
    code = _main()(["--repo-root=" + str(repo_root)])

    # Given a successful render
    assert code == 0
    out_dir = repo_root / DEFAULT_OUT
    assert out_dir.is_dir()
    assert (out_dir / "index.html").is_file()
    # The default output location is a build-artifact location, never gen/.
    assert "gen" not in DEFAULT_OUT.parts

    # When the repository's committed files are checked
    head_after = _git(repo_root, "rev-parse", "HEAD").stdout.strip()
    committed = _git(repo_root, "ls-tree", "-r", "--name-only", "HEAD").stdout.splitlines()
    staged = _git(repo_root, "ls-files", "--cached").stdout.splitlines()

    # Then the rendered output directory is absent from version control
    assert head_after == head_before
    assert _under(committed, DEFAULT_OUT) == []
    assert _under(staged, DEFAULT_OUT) == []
    rendered = sorted(
        p.relative_to(repo_root).as_posix() for p in out_dir.rglob("*") if p.is_file()
    )
    assert rendered
    for rel in rendered:
        assert rel not in committed
        assert rel not in staged


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")
def test_tools_own_repository_commits_no_rendered_site():
    gen = next(
        (p for p in Path(docs_site_renderer.__file__).resolve().parents if p.name == "gen"),
        None,
    )
    if gen is None:
        pytest.skip("docs_site_renderer is not under a gen/ directory")
    tool_root = gen.parent
    top = _git(tool_root, "rev-parse", "--show-toplevel", check=False)
    if top.returncode != 0:
        pytest.skip("the tool's own checkout is not a git repository")

    tracked = _git(
        tool_root, "ls-files", "--cached", "--", DEFAULT_OUT.as_posix()
    ).stdout.splitlines()
    assert tracked == []