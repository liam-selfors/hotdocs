# hotdocs-criterion: sha256:0353719cc08acf58e0f7a3f9c3c8a2df4e6fe6886281315334c4b05b6752ed9c
import importlib.util
import sys
from pathlib import Path

import pytest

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


def load_spec_linter():
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def build(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0
    return repo_root


def component_md(repo_root, slug):
    return repo_root / "specs" / "components" / slug / "component.md"


def append_section(repo_root, slug, section):
    path = component_md(repo_root, slug)
    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n")
    path.write_text(text + section, encoding="utf-8")


def baz_gains_change_log(repo_root):
    append_section(repo_root, "baz", "## Change log\n\n- D1.\n")


def foo_gains_scope(repo_root):
    append_section(repo_root, "foo", "## Scope\n\nAll of it.\n")


def baz_gains_scope(repo_root):
    append_section(repo_root, "baz", "## Scope\n\nAll of it.\n")


def foo_purpose_triples(repo_root):
    path = component_md(repo_root, "foo")
    text = path.read_text(encoding="utf-8")
    assert "Foo doubles a number." in text
    path.write_text(text.replace("Foo doubles a number.", "Foo triples a number."), encoding="utf-8")


def bundle_hash(repo_root):
    bundle = spec_bundle_assembler.assemble("comp-baz", repo_root)
    value = field(bundle, "spec_bundle_hash")
    assert isinstance(value, str) and value.startswith("sha256:")
    return value


@pytest.mark.parametrize(
    "edit",
    [baz_gains_change_log, foo_gains_scope],
    ids=["baz-change-log", "foo-scope"],
)
def test_edit_leaves_spec_bundle_hash_unchanged(tmp_path, edit):
    repo_root = build(tmp_path)
    before = bundle_hash(repo_root)
    edit(repo_root)
    after = bundle_hash(repo_root)
    assert after == before


@pytest.mark.parametrize(
    "edit",
    [baz_gains_scope, foo_purpose_triples],
    ids=["baz-scope", "foo-purpose"],
)
def test_edit_changes_spec_bundle_hash(tmp_path, edit):
    repo_root = build(tmp_path)
    before = bundle_hash(repo_root)
    edit(repo_root)
    after = bundle_hash(repo_root)
    assert after != before