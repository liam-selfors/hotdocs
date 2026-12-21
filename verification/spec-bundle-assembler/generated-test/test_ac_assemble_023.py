# hotdocs-criterion: sha256:8db448b4c91fa6360e83e6c48bd2dafc5c539f1e29c28701ae4b9bd63bb3d827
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


FOO_MD = "specs/components/foo/component.md"
BAZ_MD = "specs/components/baz/component.md"


def build_repo(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def append_text(repo_root, rel, text):
    path = repo_root / rel
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


def replace_text(repo_root, rel, old, new):
    path = repo_root / rel
    content = path.read_text(encoding="utf-8")
    assert old in content
    path.write_text(content.replace(old, new), encoding="utf-8")


def hash_before_after(repo_root, edit):
    build_repo(repo_root)
    before = field(spec_bundle_assembler.assemble("comp-baz", repo_root), "spec_bundle_hash")
    edit(repo_root)
    after = field(spec_bundle_assembler.assemble("comp-baz", repo_root), "spec_bundle_hash")
    assert isinstance(before, str) and before.startswith("sha256:")
    assert isinstance(after, str) and after.startswith("sha256:")
    return before, after


UNCHANGING_EDITS = {
    "baz-change-log": lambda root: append_text(root, BAZ_MD, "## Change log\n\n- D1.\n"),
    "foo-scope": lambda root: append_text(root, FOO_MD, "## Scope\n\nAll of it.\n"),
}

CHANGING_EDITS = {
    "baz-scope": lambda root: append_text(root, BAZ_MD, "## Scope\n\nAll of it.\n"),
    "foo-purpose": lambda root: replace_text(
        root, FOO_MD, "Foo doubles a number.", "Foo triples a number."
    ),
}


@pytest.mark.parametrize("name", sorted(UNCHANGING_EDITS))
def test_edit_leaves_spec_bundle_hash_unchanged(tmp_path, name):
    before, after = hash_before_after(tmp_path / "repo", UNCHANGING_EDITS[name])
    assert after == before


@pytest.mark.parametrize("name", sorted(CHANGING_EDITS))
def test_edit_changes_spec_bundle_hash(tmp_path, name):
    before, after = hash_before_after(tmp_path / "repo", CHANGING_EDITS[name])
    assert after != before