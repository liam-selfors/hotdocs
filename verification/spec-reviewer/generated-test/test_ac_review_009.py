# hotdocs-criterion: sha256:202d771f5b4eea4512c368f6e993798b09624ade59321e4a1cc0a4e4b1e9a260
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


FENCE = "`" * 3


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(comp_id, title, slug, depends_on, purpose):
    return (
        "---\n"
        "id: " + comp_id + "\n"
        "title: " + title + "\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "sealed: true\n"
        "source_path: legacy/" + slug + "/\n"
        "depends_on: " + depends_on + "\n"
        "---\n"
        "\n"
        "# " + title + "\n"
        "\n"
        "## Purpose\n"
        "\n"
        + purpose + "\n"
    )


def build_corpus(repo_root):
    specs = repo_root / "specs"

    write(
        specs / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Foo** — a test term kept in `glossed_word`.\n",
    )

    # comp-foo, exactly as testing.md gives it, plus the dep_word line.
    foo = specs / "components" / "foo"
    write(
        foo / "component.md",
        component_md("comp-foo", "Foo", "foo", "[]", "Foo doubles a number."),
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

    # comp-baz, built the same way, depending on comp-foo.
    baz = specs / "components" / "baz"
    write(
        baz / "component.md",
        component_md("comp-baz", "Baz", "baz", "[comp-foo]", "Baz returns a word."),
    )
    write(
        baz / "requirements" / "R-BAZ-001.md",
        "# R-BAZ-001\n"
        "\n"
        "**R-BAZ-001** — `baz(x)` MUST return `seen`.\n",
    )
    write(
        baz / "acceptance" / "AC-BAZ-001.md",
        "# AC-BAZ-001\n"
        "\n"
        "Covers: R-BAZ-001\n"
        "Kind: generated-test\n"
        "\n"
        + FENCE + "gherkin\n"
        "Given x = `given_word`\n"
        "When baz(x) is called\n"
        "Then it returns `dep_word`, `glossed_word`, `iface_word`,\n"
        "  `nowhere_word` and `seen<x>`\n"
        + FENCE + "\n",
    )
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
    write(baz / "constraints.md", "# Constraints\n\nNone.\n")


def load_spec_linter():
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def test_ac_review_009_only_truly_invisible_token_reported(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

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
    assert tokens == ["nowhere_word"], findings