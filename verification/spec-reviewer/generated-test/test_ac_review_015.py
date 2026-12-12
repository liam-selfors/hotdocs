# hotdocs-criterion: sha256:84722981c7b91fce9c892d4d39720b398cb8e1946140dfd6136514d3797d7cb8
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


GLOSSARY = "# Glossary\n\n- **Foo** \u2014 a test term.\n"

COMPONENT = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [team-a]\n"
    "sealed: true\n"
    "source_path: legacy/foo/\n"
    "depends_on: []\n"
    "---\n"
    "\n"
    "# Foo\n"
    "\n"
    "## Purpose\n"
    "\n"
    "Foo doubles a number.\n"
)

REQUIREMENT = "# R-FOO-001\n\n**R-FOO-001** \u2014 `foo(x)` MUST return `2 * x`.\n"

LIBRARY = "# Library\n\n```\nfoo(x: int) -> int\n```\n"

CONSTRAINTS = "# Constraints\n\nNone.\n"

ROW = (
    "# `Row`\n\n```json\n{\"row_id\": 1, \"note\": null}\n```\n\n"
    "`row_id` is never `None`; `note` is `nullable`, an `int` or `str`.\n"
)

CRITERION_FIRST = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given x = 2 and row_id = 1\n"
    "When foo(x) is called\n"
    "Then it returns 4\n"
    "```\n"
)

CRITERION_SECOND = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given x = 2 and row_id = 1 in a Row whose note is nullable\n"
    "When foo(x) is called\n"
    "Then it returns 4\n"
    "```\n"
)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root, criterion_text):
    write(repo_root / "specs" / "glossary.md", GLOSSARY)
    comp = repo_root / "specs" / "components" / "foo"
    write(comp / "component.md", COMPONENT)
    write(comp / "requirements" / "R-FOO-001.md", REQUIREMENT)
    write(comp / "acceptance" / "AC-FOO-001.md", criterion_text)
    write(comp / "interface" / "library.md", LIBRARY)
    write(comp / "interface" / "data" / "Row.md", ROW)
    write(comp / "constraints.md", CONSTRAINTS)


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_uncovered_interface_facts_reported_after_other_findings(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root, CRITERION_FIRST)
    assert_lint_clean(repo_root)

    report = spec_reviewer.check(["comp-foo"], repo_root)
    findings = list(field(report, "findings"))

    uncovered_positions = [
        i for i, f in enumerate(findings) if field(f, "kind") == "uncovered"
    ]
    assert len(uncovered_positions) == 3, findings
    # They come after any other finding: they are the last three.
    assert uncovered_positions == [len(findings) - 3, len(findings) - 2, len(findings) - 1]

    uncovered = [findings[i] for i in uncovered_positions]
    assert [field(f, "token") for f in uncovered] == ["Row", "note", "nullable"]
    for f in uncovered:
        assert field(f, "criterion_id") == "comp-foo"
    assert field(uncovered[0], "message") == (
        "`Row` is in comp-foo's interface but no criterion names it"
    )

    tokens = [field(f, "token") for f in findings]
    for forbidden in ("row_id", "None", "int", "str"):
        assert forbidden not in tokens, findings


def test_no_uncovered_when_criterion_names_every_fact(tmp_path):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root, CRITERION_SECOND)
    assert_lint_clean(repo_root)

    report = spec_reviewer.check(["comp-foo"], repo_root)
    findings = list(field(report, "findings"))
    assert [f for f in findings if field(f, "kind") == "uncovered"] == []


def test_main_reports_uncovered_advisory_and_strict_fails(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    build_corpus(repo_root, CRITERION_FIRST)
    assert_lint_clean(repo_root)

    code = spec_reviewer.main(["comp-foo", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 0
    assert (
        "comp-foo: uncovered: `nullable` is in comp-foo's interface but no criterion names it"
        in out.splitlines()
    ), out

    strict_code = spec_reviewer.main(
        ["comp-foo", "--strict", "--repo-root=" + str(repo_root)]
    )
    capsys.readouterr()
    assert strict_code == 1