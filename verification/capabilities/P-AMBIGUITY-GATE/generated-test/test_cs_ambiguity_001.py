# hotdocs-criterion: sha256:6b4578461157a33dd3eb564fa231ddd7c91b38bfbe47b926a0b54b54b3c5b098
"""CS-AMBIGUITY-001: a requirement with no covering acceptance criterion is a
fail-severity spec-linter finding, and the merge is blocked before any
generation runs."""

import importlib.util
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _load_spec_linter():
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


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    specs = repo_root / "specs"
    _write(
        specs / "glossary.md",
        "# Glossary\n"
        "\n"
        "Canonical vocabulary for this fixture corpus.\n"
        "\n"
        "- **Widget** — a thing the foo component counts.\n",
    )
    comp = specs / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: []\n"
        "uses_var: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Counts widgets.\n"
        "\n"
        "## Behavior\n"
        "\n"
        "- `R-FOO-001` — counting an empty list.\n"
        "- `R-FOO-002` — counting a non-empty list.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "`count([])` MUST return `0`.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n"
        "\n"
        "`count(items)` MUST return the number of entries in `items`.\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "count(items: list) -> int\n"
        "```\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given an empty list\n"
        "When count is called on it\n"
        "Then the result is 0\n"
        "```\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-002.md",
        "# AC-FOO-002\n"
        "\n"
        "Covers: R-FOO-002\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a list of three items\n"
        "When count is called on it\n"
        "Then the result is 3\n"
        "```\n",
    )
    return comp


def test_uncovered_requirement_blocks_merge_before_generation(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    comp = _build_corpus(repo_root)

    spec_linter = _load_spec_linter()

    # The corpus is otherwise lint-clean: with every requirement covered,
    # there are no hard failures.
    baseline = spec_linter.lint(None, repo_root)
    assert field(baseline, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(baseline, "findings")
        if field(f, "severity") == "fail"
    ]

    # The spec change: R-FOO-002 stays in the Behavior section, but loses its
    # only covering acceptance criterion.
    (comp / "acceptance" / "AC-FOO-002.md").unlink()

    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))
    fails = [f for f in findings if field(f, "severity") == "fail"]

    assert field(report, "hard_failures") >= 1
    assert fails, "expected at least one fail-severity finding"
    assert any(
        "R-FOO-002" in str(field(f, "file")) or "R-FOO-002" in str(field(f, "message"))
        for f in fails
    ), [(field(f, "rule_id"), field(f, "file"), field(f, "message")) for f in fails]

    # The merge gate: the lint step exits 1 on a fail-severity finding.
    exit_code = spec_linter.main(["--repo-root=" + str(repo_root), "--format=json"])
    capsys.readouterr()
    assert exit_code == 1

    # Blocked before generation: nothing was generated or verified.
    assert not (repo_root / "gen").exists()
    assert not (repo_root / "verification").exists()