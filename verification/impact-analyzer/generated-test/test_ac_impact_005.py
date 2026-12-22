# hotdocs-criterion: sha256:234ef79dfcfba83a5b77b3abb6bb6798766fb1cd3df7a61c491d862b834347e6
"""AC-IMPACT-005: a changed product capability pulls in every component that
realizes it, tagged transitive-capability, via the P-<id>."""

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


def write_glossary(repo):
    write(
        repo / "specs" / "glossary.md",
        "# Glossary\n\n- **Fixture** — a test component.\n",
    )


def capability_text(then_line):
    return (
        "---\n"
        + "id: P-ZERO-EDIT\n"
        + "title: Zero Edit\n"
        + "status: draft\n"
        + "owners: [test-team]\n"
        + "---\n"
        + "\n"
        + "# Zero Edit\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "A user MUST be able to run the fixture without editing anything.\n"
        + "\n"
        + "## Capability scenarios\n"
        + "\n"
        + "```gherkin\n"
        + "Given a fresh checkout\n"
        + "When the user runs the fixture\n"
        + then_line
        + "\n"
        + "```\n"
    )


def write_component(repo, slug, extra_frontmatter_lines):
    upper = slug.upper()
    title = slug.title()
    base = repo / "specs" / "components" / slug
    lines = [
        "---",
        "id: comp-" + slug,
        "title: " + title,
        "status: draft",
        "owners: [test-team]",
    ]
    lines.extend(extra_frontmatter_lines)
    lines.append("---")
    lines.append("")
    lines.append("# " + title)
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
        lines.append("")
        lines.append("## " + section)
        lines.append("")
        lines.append("Fixture text.")
    write(base / "component.md", "\n".join(lines) + "\n")
    write(
        base / "requirements" / ("R-" + upper + "-001.md"),
        "# R-" + upper + "-001\n\nThe component MUST return its input unchanged.\n",
    )
    write(
        base / "acceptance" / ("AC-" + upper + "-001.md"),
        "# AC-"
        + upper
        + "-001\n\nCovers: R-"
        + upper
        + "-001\nKind: generated-test\n\n```gherkin\nGiven 1\nWhen it runs\nThen it returns 1\n```\n",
    )
    write(
        base / "constraints.md",
        "# Constraints\n\n- The component MUST finish within 1 second.\n",
    )
    write(
        base / "interface" / "library.md",
        "# Library\n\n```\nrun(x: int) -> int\n```\n",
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
    # 1. "before" corpus
    write_glossary(repo)
    write(
        repo / "specs" / "product" / "P-ZERO-EDIT.md",
        capability_text("Then it MUST succeed with no edits"),
    )
    write_component(repo, "foo", ["realizes: [P-ZERO-EDIT]"])
    # 2. commit A on main
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "A")
    # 3. feature branch
    git(repo, "switch", "-q", "-c", "feature")
    # 4. change only the capability's scenarios, in the working tree
    write(
        repo / "specs" / "product" / "P-ZERO-EDIT.md",
        capability_text("Then it MUST succeed with no edits and print a summary"),
    )


def find_entry(impacted, component_id):
    matches = [e for e in impacted if field(e, "component_id") == component_id]
    assert len(matches) == 1, impacted
    return matches[0]


def test_ac_impact_005_changed_capability_includes_realizing_component(tmp_path, capsys):
    repo = tmp_path
    build_repo(repo)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0

    # comp-foo's own spec files are unchanged; only the capability changed.
    code = impact_analyzer.main(
        ["--changed", "P-ZERO-EDIT", "--repo-root", str(repo), "--format=json"]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err
    report = json.loads(captured.out)

    assert field(report, "precondition_error") is None
    entry = find_entry(field(report, "impacted"), "comp-foo")
    assert field(entry, "reason") == "transitive-capability"
    assert field(entry, "via") == "P-ZERO-EDIT"


def test_ac_impact_005_library_report(tmp_path):
    repo = tmp_path
    build_repo(repo)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo).hard_failures == 0

    report = impact_analyzer.compute_blast_radius(["P-ZERO-EDIT"], repo)
    assert field(report, "precondition_error") is None
    entry = find_entry(field(report, "impacted"), "comp-foo")
    assert field(entry, "reason") == "transitive-capability"
    assert field(entry, "via") == "P-ZERO-EDIT"