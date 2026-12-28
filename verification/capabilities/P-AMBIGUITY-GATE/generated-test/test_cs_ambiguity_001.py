# hotdocs-criterion: sha256:e55bbf7b27cefa157a172faf987d5e7e7b8294aa8f446d7fe0d7e27d9bee8e85
"""CS-AMBIGUITY-001: an uncovered requirement is caught by spec-linter
with a fail-severity finding, blocking the merge before generation runs."""

import importlib.util
import json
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


def build_fixture(repo_root):
    specs = repo_root / "specs"
    write(
        specs / "glossary.md",
        "# Glossary\n\nCanonical vocabulary for this fixture corpus.\n",
    )
    comp = specs / "components" / "foo"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "depends_on: []\n"
        "realizes: []\n"
        "uses_var: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo returns fixed numbers for testing.\n"
        "\n"
        "## Behavior\n"
        "\n"
        "- `R-FOO-001`: `foo()` returns 1.\n"
        "- `R-FOO-002`: `bar()` returns 2.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n`foo()` MUST return `1`.\n",
    )
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n`bar()` MUST return `2`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given nothing\n"
        "When foo is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n"
        "\n"
        "Covers: R-FOO-002\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given nothing\n"
        "When bar is called\n"
        "Then it returns 2\n"
        "```\n",
    )
    return comp


def snapshot(repo_root):
    return sorted(
        str(p.relative_to(repo_root)) for p in repo_root.rglob("*") if p.is_file()
    )


def test_uncovered_requirement_fails_lint_and_blocks_merge(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    comp = build_fixture(repo_root)
    spec_linter = load_spec_linter()

    # Precondition: the fully covered corpus is lint-clean.
    baseline = spec_linter.lint(None, repo_root)
    assert field(baseline, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(baseline, "findings")
        if field(f, "severity") == "fail"
    ]

    # The spec change: R-FOO-002 stays in Behavior and requirements/, but
    # loses its only covering acceptance criterion.
    (comp / "acceptance" / "AC-FOO-002.md").unlink()
    before = snapshot(repo_root)

    report = spec_linter.lint(None, repo_root)
    findings = field(report, "findings")
    fails = [f for f in findings if field(f, "severity") == "fail"]
    assert field(report, "hard_failures") >= 1
    assert fails, "expected a fail-severity finding for the uncovered requirement"
    assert any(
        "R-FOO-002" in str(field(f, "file")) or "R-FOO-002" in str(field(f, "message"))
        for f in fails
    ), [(field(f, "rule_id"), field(f, "file"), field(f, "message")) for f in fails]

    # The merge gate: the linter's CLI exits 1 on a fail-severity finding.
    capsys.readouterr()
    code = spec_linter.main(["--repo-root=" + str(repo_root), "--format=json"])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    assert any(f["severity"] == "fail" for f in doc["findings"])
    assert doc["summary"]["hard_failures"] >= 1

    # Blocked before generation: linting produced no generation or
    # verification artifacts at all.
    after = snapshot(repo_root)
    assert after == before
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()