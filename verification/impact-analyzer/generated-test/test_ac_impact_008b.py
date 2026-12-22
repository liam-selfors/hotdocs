# hotdocs-criterion: sha256:268daeb7c1c9b79c5e4f35509ea83f6afa3f6009241600d20a7b988fa8e5948d
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import impact_analyzer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def git(repo, *args):
    subprocess.run(
        [
            "git",
            "-c", "user.name=hotdocs-test",
            "-c", "user.email=test@example.com",
            "-c", "commit.gpgsign=false",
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
    base = repo / "specs" / "components" / slug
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
    body = ["", "# " + title]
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
        body += ["", "## " + section, "", "Text for " + section.lower() + "."]
    write(base / "component.md", "\n".join(fm + body) + "\n")
    write(
        base / "requirements" / ("R-" + upper + "-001.md"),
        "# R-" + upper + "-001\n\nThe component MUST return its input unchanged.\n",
    )
    write(
        base / "acceptance" / ("AC-" + upper + "-001.md"),
        "# AC-" + upper + "-001\n\n"
        "Covers: R-" + upper + "-001\n"
        "Kind: generated-test\n\n"
        "```gherkin\n"
        "Given 1\n"
        "When it runs\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(
        base / "constraints.md",
        "# Constraints\n\n- The component MUST finish within 1 second.\n",
    )
    write(
        base / "interface" / "library.md",
        "# Library\n\n```\nrun(x: int) -> int\n```\n",
    )
    for gid, sentence in (guarantees or {}).items():
        write(
            base / "interface" / "guarantees" / (gid + ".md"),
            "# " + gid + "\n\nThe component MUST " + sentence + ".\n",
        )


def load_spec_linter():
    gen = next(p for p in Path(impact_analyzer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def build_repo(repo):
    write(repo / "specs" / "glossary.md", "# Glossary\n\n- **Fixture** — a test component.\n")
    write_component(
        repo,
        "foo",
        guarantees={
            "G-FOO-001": "return results in sorted order",
            "G-FOO-002": "never return an empty list",
        },
    )
    write_component(
        repo,
        "bar",
        depends_on=["comp-foo"],
        depends_on_guarantees=["G-FOO-001"],
    )
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    git(repo, "switch", "-q", "-c", "feature")
    # Change G-FOO-002 only; G-FOO-001 stays byte-identical.
    write(
        repo / "specs" / "components" / "foo" / "interface" / "guarantees" / "G-FOO-002.md",
        "# G-FOO-002\n\nThe component MUST never return a list longer than ten items.\n",
    )


def test_ac_impact_008b(tmp_path, capsys):
    repo = tmp_path
    build_repo(repo)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0

    capsys.readouterr()
    code = impact_analyzer.main(
        ["--changed", "comp-foo", "--repo-root", str(repo), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code == 0, out
    report = json.loads(out)
    assert report["precondition_error"] is None
    impacted = report["impacted"]

    ids_reasons = [(e["component_id"], e["reason"]) for e in impacted]
    assert ("comp-foo", "direct") in ids_reasons

    bar_guarantee = [
        e for e in impacted
        if e["component_id"] == "comp-bar" and e["reason"] == "transitive-guarantee"
    ]
    assert bar_guarantee == [], impacted

    # Library interface, same expectation.
    lib_report = impact_analyzer.compute_blast_radius(["comp-foo"], repo)
    assert field(lib_report, "precondition_error") is None
    lib_impacted = field(lib_report, "impacted")
    assert any(
        field(e, "component_id") == "comp-foo" and field(e, "reason") == "direct"
        for e in lib_impacted
    )
    assert not any(
        field(e, "component_id") == "comp-bar"
        and field(e, "reason") == "transitive-guarantee"
        for e in lib_impacted
    ), lib_impacted