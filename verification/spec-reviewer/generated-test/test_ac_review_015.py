# hotdocs-criterion: sha256:0766ff5ce738e7750b5b69c79666c8740f795c3fb90fcf64a9c61270ae549e77
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


ROW_MD = "# `Row`\n\n```json\n{\"row_id\": 1, \"note\": null}\n```\n\n`row_id` is never `None`; `note` is `nullable`, an `int` or `str`.\n"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root, extra_line):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Foo** — a test term.\n",
    )
    foo = repo_root / "specs" / "components" / "foo"
    write(
        foo / "component.md",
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
        "Foo doubles a number.\n",
    )
    write(
        foo / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** — `foo(x)` MUST return `2 * x`.\n",
    )
    write(
        foo / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = 2 and a row whose row_id is 7\n"
        + extra_line
        + "When foo(x) is called\n"
        "Then it returns 4\n"
        "```\n",
    )
    write(
        foo / "interface" / "library.md",
        "# Library\n\n```\nfoo(x: int) -> int\n```\n",
    )
    write(foo / "interface" / "data" / "Row.md", ROW_MD)
    write(foo / "constraints.md", "# Constraints\n\nNone.\n")


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def first_corpus(tmp_path):
    repo_root = tmp_path / "repo1"
    build_corpus(repo_root, "")
    return repo_root


def test_uncovered_facts_reported_in_order(tmp_path):
    repo_root = first_corpus(tmp_path)
    acc = (repo_root / "specs/components/foo/acceptance/AC-FOO-001.md").read_text()
    assert "row_id" in acc
    for word in ("note", "Row", "nullable"):
        assert word not in acc
    assert_lint_clean(repo_root)

    report = spec_reviewer.check(["comp-foo"], repo_root)
    findings = list(field(report, "findings"))

    uncovered = [f for f in findings if field(f, "kind") == "uncovered"]
    assert len(uncovered) == 3
    assert [field(f, "criterion_id") for f in uncovered] == ["comp-foo"] * 3
    assert [field(f, "token") for f in uncovered] == ["Row", "note", "nullable"]
    # They come after any other finding.
    assert findings[len(findings) - 3:] == uncovered
    assert field(uncovered[0], "message") == (
        "`Row` is in comp-foo's interface but no criterion names it"
    )
    for f in findings:
        assert field(f, "token") not in ("row_id", "None", "int", "str")


def test_no_uncovered_when_criterion_names_all(tmp_path):
    repo_root = tmp_path / "repo2"
    build_corpus(repo_root, "And the Row has a note that is nullable\n")
    acc = (repo_root / "specs/components/foo/acceptance/AC-FOO-001.md").read_text()
    for word in ("row_id", "note", "Row", "nullable"):
        assert word in acc
    assert_lint_clean(repo_root)

    report = spec_reviewer.check(["comp-foo"], repo_root)
    findings = list(field(report, "findings"))
    assert not [f for f in findings if field(f, "kind") == "uncovered"]


def test_main_advisory_and_strict(tmp_path, capsys):
    repo_root = first_corpus(tmp_path)
    assert_lint_clean(repo_root)

    code = spec_reviewer.main(["comp-foo", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 0
    assert (
        "comp-foo: uncovered: `nullable` is in comp-foo's interface but no criterion names it"
        in out.splitlines()
    )

    strict_code = spec_reviewer.main(
        ["comp-foo", "--strict", "--repo-root=" + str(repo_root)]
    )
    capsys.readouterr()
    assert strict_code == 1