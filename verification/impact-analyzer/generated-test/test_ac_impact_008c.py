# hotdocs-criterion: sha256:6e368bac0806b6dfdb36bd48f222a9bd067ac377e84e2c95fa928f7145b28204
"""AC-IMPACT-008c: narrowing by depends_on_guarantees still includes the
dependent when one of its specifically declared guarantees changed."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import impact_analyzer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_spec_linter():
    gen = next(
        p for p in Path(impact_analyzer.__file__).resolve().parents if p.name == "gen"
    )
    base = gen / "spec-linter"
    path = (
        base / "spec_linter.py"
        if (base / "spec_linter.py").is_file()
        else base / "spec_linter" / "__init__.py"
    )
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def git(repo, *args):
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=hotdocs-test",
            "-c",
            "user.email=test@example.com",
            "-c",
            "commit.gpgsign=false",
        ]
        + list(args),
        cwd=str(repo),
        check=True,
        capture_output=True,
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_component(repo, slug, depends_on=None, depends_on_guarantees=None, guarantees=None):
    upper = slug.upper()
    title = slug.title()
    root = repo / "specs" / "components" / slug

    fm = [
        "---",
        "id: comp-" + slug,
        "title: " + title,
        "status: draft",
        "owners: [test-team]",
        "sealed: true",
        "source_path: legacy/" + slug + "/",
    ]
    if depends_on is not None:
        fm.append("depends_on: [" + ", ".join(depends_on) + "]")
    if depends_on_guarantees is not None:
        fm.append("depends_on_guarantees: [" + ", ".join(depends_on_guarantees) + "]")
    fm.append("---")

    body = ["", "# " + title, ""]
    for section in [
        "Purpose",
        "Scope",
        "Definitions",
        "Behavior",
        "Interfaces",
        "Acceptance criteria",
        "Open questions",
        "Change log",
    ]:
        body.append("## " + section)
        body.append("")
        body.append("Fixture text for this section.")
        body.append("")
    write(root / "component.md", "\n".join(fm + body))

    rid = "R-" + upper + "-001"
    write(
        root / "requirements" / (rid + ".md"),
        "# " + rid + "\n\nThe component MUST return its input unchanged.\n",
    )
    acid = "AC-" + upper + "-001"
    write(
        root / "acceptance" / (acid + ".md"),
        "# "
        + acid
        + "\n\nCovers: "
        + rid
        + "\nKind: generated-test\n\n```gherkin\nGiven 1\nWhen it runs\nThen it returns 1\n```\n",
    )
    write(
        root / "constraints.md",
        "# Constraints\n\n- The component MUST finish within 1 second.\n",
    )
    write(
        root / "interface" / "library.md",
        "# Library\n\n```\nrun(x: int) -> int\n```\n",
    )
    for gid, sentence in (guarantees or {}).items():
        write_guarantee(repo, slug, gid, sentence)


def write_guarantee(repo, slug, gid, sentence):
    write(
        repo / "specs" / "components" / slug / "interface" / "guarantees" / (gid + ".md"),
        "# " + gid + "\n\nThe component MUST " + sentence + ".\n",
    )


def test_ac_impact_008c(tmp_path, capsys):
    repo = tmp_path
    write(
        repo / "specs" / "glossary.md",
        "# Glossary\n\n- **Fixture** — a test component.\n",
    )
    write_component(
        repo,
        "foo",
        guarantees={
            "G-FOO-001": "return results in input order",
            "G-FOO-002": "never write to disk",
        },
    )
    write_component(
        repo,
        "bar",
        depends_on=["comp-foo"],
        depends_on_guarantees=["G-FOO-001"],
    )

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0

    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    git(repo, "switch", "-q", "-c", "feature")

    # Change G-FOO-001 only.
    write_guarantee(repo, "foo", "G-FOO-001", "return results sorted by key")

    assert spec_linter.lint(None, repo).hard_failures == 0

    code = impact_analyzer.main(
        ["--changed", "comp-foo", "--repo-root", str(repo), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code == 0, out

    report = json.loads(out)
    assert field(report, "precondition_error") is None

    impacted = field(report, "impacted")
    bar_entries = [e for e in impacted if field(e, "component_id") == "comp-bar"]
    assert len(bar_entries) == 1, impacted
    bar = bar_entries[0]
    assert field(bar, "reason") == "transitive-guarantee"
    assert field(bar, "via") == "comp-foo"
    gids = field(bar, "guarantee_ids")
    assert "G-FOO-001" in gids
    assert gids == ["G-FOO-001"]