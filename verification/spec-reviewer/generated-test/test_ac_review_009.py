# hotdocs-criterion: sha256:2f6d42a76e6a0917e1d99256dbf6c4d41e37145de26cc7d6883fb88889e3bda1
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


FENCE = "```"


def build_baz_corpus(repo_root):
    specs = repo_root / "specs"
    write(
        specs / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Foo** — a test term, kept in `glossed_word`.\n",
    )

    foo = specs / "components" / "foo"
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
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — `foo(x)` MUST return `2 * x`.\n",
    )
    write(
        foo / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given x = 2\n"
        "When foo(x) is called\n"
        "Then it returns 4\n"
        + FENCE + "\n",
    )
    write(
        foo / "interface" / "library.md",
        "# Library\n"
        "\n"
        + FENCE + "\n"
        "foo(x: int) -> int\n"
        + FENCE + "\n"
        "\n"
        "Returns `dep_word`.\n",
    )
    write(foo / "constraints.md", "# Constraints\n\nNone.\n")

    baz = specs / "components" / "baz"
    write(
        baz / "component.md",
        "---\n"
        "id: comp-baz\n"
        "title: Baz\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "sealed: true\n"
        "source_path: legacy/baz/\n"
        "depends_on: [comp-foo]\n"
        "---\n"
        "\n"
        "# Baz\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Baz adds one.\n",
    )
    write(baz / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        baz / "interface" / "library.md",
        "# Library\n"
        "\n"
        + FENCE + "\n"
        "baz(x: int) -> int\n"
        + FENCE + "\n"
        "\n"
        "Returns `iface_word`.\n",
    )
    write(
        baz / "requirements" / "R-BAZ-001.md",
        "# R-BAZ-001\n"
        "\n"
        "**R-BAZ-001** — `baz(x)` MUST return `x + 1`, as `seen`.\n",
    )
    write(
        baz / "acceptance" / "AC-BAZ-001.md",
        "# AC-BAZ-001\n"
        "\n"
        "Covers: R-BAZ-001\n"
        "Kind: generated-test\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given x = 2 and `given_word`\n"
        "When baz(x) is called\n"
        "Then it returns 3, `dep_word`, `glossed_word`, `iface_word`, `nowhere_word` and `seen<x>`\n"
        + FENCE + "\n",
    )


def load_spec_linter():
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def test_ac_review_009_only_unseen_when_then_token_is_reported(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_baz_corpus(repo_root)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    report = spec_reviewer.check(["comp-baz"], repo_root)

    findings = field(report, "findings")
    tokens = [
        field(f, "token")
        for f in findings
        if field(f, "criterion_id") == "AC-BAZ-001"
        and field(f, "kind") == "invisible_reference"
    ]
    assert tokens == ["nowhere_word"]