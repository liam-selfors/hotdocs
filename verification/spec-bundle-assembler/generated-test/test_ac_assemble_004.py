# hotdocs-criterion: sha256:b2c96c9d5f068d602eb35ee46ac7c2dd9574bce7f56f295d66c797b8c001d719
import importlib.util
import sys
from pathlib import Path

import spec_bundle_assembler


def component_files(slug, depends_on="[]", extra_frontmatter="", purpose="Foo doubles a number."):
    """The files of one fixture component, keyed by path under repo_root."""
    upper = slug.upper()
    base = f"specs/components/{slug}/"
    return {
        base + "component.md": (
            "---\n"
            f"id: comp-{slug}\n"
            f"title: {slug.capitalize()}\n"
            "status: draft\n"
            "owners: [team-a]\n"
            "sealed: true\n"
            f"source_path: legacy/{slug}/\n"
            f"depends_on: {depends_on}\n"
            + extra_frontmatter +
            "---\n"
            "\n"
            f"# {slug.capitalize()}\n"
            "\n"
            "## Purpose\n"
            "\n"
            f"{purpose}\n"
        ),
        base + f"requirements/R-{upper}-001.md": (
            f"# R-{upper}-001\n"
            "\n"
            f"**R-{upper}-001** — `foo(x)` MUST return `2 * x`.\n"
        ),
        base + f"acceptance/AC-{upper}-001.md": (
            f"# AC-{upper}-001\n"
            "\n"
            f"Covers: R-{upper}-001\n"
            "Kind: generated-test\n"
            "\n"
            "```gherkin\n"
            "Given x = 2\n"
            "When foo(x) is called\n"
            "Then it returns 4\n"
            "```\n"
        ),
        base + "interface/library.md": "# Library\n\n```\nfoo(x: int) -> int\n```\n",
        base + "constraints.md": "# Constraints\n\nNone.\n",
    }


def write_fixture(repo_root, files):
    files = {"specs/glossary.md": "# Glossary\n\n- **Foo** — a test term.\n", **files}
    for rel, text in files.items():
        path = repo_root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _load_spec_linter():
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def _assert_lint_clean(repo_root):
    spec_linter = _load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_ac_assemble_004_glossary_is_current_glossary_content(tmp_path):
    repo_root = tmp_path / "repo"
    files = component_files("foo")
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)

    glossary_path = repo_root / "specs" / "glossary.md"

    # Content with no leading or trailing whitespace, so it is the same
    # whether or not the assembler strips the document's body.
    first = (
        "# Glossary\n"
        "\n"
        "- **Foo** — a test term.\n"
        "- **Widget** — a second term, first version."
    )
    glossary_path.write_text(first, encoding="utf-8")
    _assert_lint_clean(repo_root)

    for component_id in ("comp-foo", "comp-baz"):
        bundle = spec_bundle_assembler.assemble(component_id, repo_root)
        assert field(bundle, "glossary") == glossary_path.read_text(encoding="utf-8")
        assert field(bundle, "glossary") == first

    # The bundle reflects the glossary's *current* content, not a cached one.
    second = (
        "# Glossary\n"
        "\n"
        "- **Foo** — a test term.\n"
        "- **Widget** — a second term, revised.\n"
        "- **Gadget** — a third term."
    )
    glossary_path.write_text(second, encoding="utf-8")
    _assert_lint_clean(repo_root)

    for component_id in ("comp-foo", "comp-baz"):
        bundle = spec_bundle_assembler.assemble(component_id, repo_root)
        assert field(bundle, "glossary") == glossary_path.read_text(encoding="utf-8")
        assert field(bundle, "glossary") == second