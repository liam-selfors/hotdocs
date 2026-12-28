# hotdocs-criterion: sha256:e19f164f9f56930e5aabc2265f5adbd3fd7742121dc4f973c0b75238e0fa85b1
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


def _assert_glossary_matches(bundle, repo_root):
    text = (repo_root / "specs" / "glossary.md").read_text(encoding="utf-8")
    glossary = field(bundle, "glossary")
    assert isinstance(glossary, str)
    # The full current content of specs/glossary.md, exactly (allowing only
    # the documented stripping of a document body's surrounding whitespace).
    assert glossary in (text, text.strip()), (glossary, text)
    assert glossary.strip() == text.strip()


def test_glossary_equals_current_glossary_for_any_component(tmp_path):
    repo_root = tmp_path / "repo"
    files = dict(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    _assert_lint_clean(repo_root)

    for component_id in ("comp-foo", "comp-baz"):
        bundle = spec_bundle_assembler.assemble(component_id, repo_root)
        _assert_glossary_matches(bundle, repo_root)
        assert "**Foo** — a test term." in field(bundle, "glossary")


def test_glossary_reflects_changed_glossary_content(tmp_path):
    repo_root = tmp_path / "repo"
    write_fixture(repo_root, component_files("foo"))
    _assert_lint_clean(repo_root)

    first = spec_bundle_assembler.assemble("comp-foo", repo_root)
    _assert_glossary_matches(first, repo_root)

    new_text = (
        "# Glossary\n"
        "\n"
        "- **Foo** — a test term.\n"
        "- **Widget** — a second, newly added term\n"
        "  that spans two lines.\n"
    )
    (repo_root / "specs" / "glossary.md").write_text(new_text, encoding="utf-8")
    _assert_lint_clean(repo_root)

    second = spec_bundle_assembler.assemble("comp-foo", repo_root)
    _assert_glossary_matches(second, repo_root)
    assert "**Widget** — a second, newly added term\n  that spans two lines." in field(second, "glossary")
    assert field(second, "glossary") != field(first, "glossary")


def test_glossary_is_also_readable_as_mapping(tmp_path):
    repo_root = tmp_path / "repo"
    write_fixture(repo_root, component_files("foo"))
    _assert_lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    text = (repo_root / "specs" / "glossary.md").read_text(encoding="utf-8")
    assert bundle["glossary"] in (text, text.strip())
    assert bundle.get("glossary") == bundle["glossary"]