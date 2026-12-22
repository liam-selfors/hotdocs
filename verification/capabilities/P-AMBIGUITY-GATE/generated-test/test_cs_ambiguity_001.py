# hotdocs-criterion: sha256:caddc6d09cdbc3768d61f4d8066a3712697a773757e6d48f0fd5a7c97bbe4249
"""CS-AMBIGUITY-001: an uncovered requirement is caught by spec-linter as a
fail-severity finding, and the merge is blocked before generation runs."""

import importlib.util
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_spec_linter():
    gen = next(
        p
        for p in Path(capability_scenario_verifier.__file__).resolve().parents
        if p.name == "gen"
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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(requirement_ids):
    lines = [
        "---",
        "id: comp-foo",
        "title: Foo",
        "status: draft",
        "owners: [pipeline-team]",
        "depends_on: []",
        "realizes: []",
        "uses_var: []",
        "sealed: true",
        "source_path: legacy/foo/",
        "---",
        "",
        "# Foo",
        "",
        "## Purpose",
        "",
        "Foo returns a greeting for a name.",
        "",
        "## Behavior",
        "",
    ]
    for rid in requirement_ids:
        lines.append("- " + rid)
    lines.append("")
    return "\n".join(lines)


def requirement_md(rid, text):
    return "# " + rid + "\n\n" + text + "\n"


def acceptance_md(acid, covers):
    return (
        "# " + acid + "\n"
        + "\n"
        + "Covers: " + covers + "\n"
        + "Kind: generated-test\n"
        + "\n"
        + "```gherkin\n"
        + "Given a name \"Ada\"\n"
        + "When foo is called with it\n"
        + "Then the result is \"Hello, Ada\"\n"
        + "```\n"
    )


def build_clean_corpus(repo_root):
    specs = repo_root / "specs"
    write(
        specs / "glossary.md",
        "# Glossary\n\nCanonical vocabulary for this fixture corpus.\n",
    )
    comp = specs / "components" / "foo"
    write(comp / "component.md", component_md(["R-FOO-001"]))
    write(
        comp / "requirements" / "R-FOO-001.md",
        requirement_md(
            "R-FOO-001",
            "`foo(name)` MUST return the string `Hello, ` followed by `name`.",
        ),
    )
    write(comp / "acceptance" / "AC-FOO-001.md", acceptance_md("AC-FOO-001", "R-FOO-001"))
    write(repo_root / "legacy" / "foo" / "foo.py", "def foo(name):\n    return 'Hello, ' + name\n")


def add_uncovered_requirement(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(comp / "component.md", component_md(["R-FOO-001", "R-FOO-002"]))
    write(
        comp / "requirements" / "R-FOO-002.md",
        requirement_md(
            "R-FOO-002",
            "`foo(name)` MUST raise `ValueError` when `name` is empty.",
        ),
    )


def mentions(finding, token):
    return token in str(field(finding, "file")) or token in str(field(finding, "message"))


def test_cs_ambiguity_001_uncovered_requirement_blocks_merge(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_clean_corpus(repo_root)

    spec_linter = load_spec_linter()

    # Precondition: the corpus is otherwise lint-clean.
    clean = spec_linter.lint(None, repo_root)
    assert clean.hard_failures == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(clean, "findings")
    ]

    # The spec change: a Behavior requirement with no covering criterion.
    add_uncovered_requirement(repo_root)

    report = spec_linter.lint(None, repo_root)
    findings = field(report, "findings")
    fail_findings = [f for f in findings if field(f, "severity") == "fail"]
    assert fail_findings, "expected a fail-severity finding for an uncovered requirement"
    assert any(mentions(f, "R-FOO-002") for f in fail_findings), [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in fail_findings
    ]
    assert field(report, "hard_failures") >= 1

    # The merge gate: spec-linter's CLI exits 1 on a fail-severity finding.
    exit_code = spec_linter.main(["--repo-root=" + str(repo_root), "--format=json"])
    capsys.readouterr()
    assert exit_code == 1

    # Blocked before generation: nothing was generated or verified.
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()