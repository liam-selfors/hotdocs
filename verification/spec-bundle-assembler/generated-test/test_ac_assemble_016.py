# hotdocs-criterion: sha256:4b5b661faeaff0602ce222723f58fe589a658ab2188897768f9084bd390e7835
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


RULES_TEXT = (
    "---\n"
    "id: arch-rules\n"
    "title: Rules\n"
    "status: draft\n"
    "owners: [team-a]\n"
    "depends_on: []\n"
    "---\n"
    "\n"
    "# Rules\n"
    "\n"
    "Foo rounds down.\n"
)

MARKER = "\n## Implements: specs/architecture/rules.md\n\n"


def build(repo_root, implements_path, with_rules=True):
    files = component_files("foo")
    files["specs/components/foo/interface/library.md"] = (
        "# Library\n\n```\nfoo(x: int) -> int\n```\n\n"
        "Implements: `" + implements_path + "`\n"
    )
    if with_rules:
        files["specs/architecture/rules.md"] = RULES_TEXT
    write_fixture(repo_root, files)


def check_interface(interface):
    assert isinstance(interface, str)
    idx = interface.find(MARKER)
    assert idx != -1, "marker not found in interface: " + repr(interface)
    rest = interface[idx + len(MARKER):]
    expected = RULES_TEXT.rstrip()
    assert rest.startswith(expected), repr(rest)
    assert rest[len(expected):].strip() == ""
    # The full text as read, including frontmatter, follows immediately.
    assert rest.startswith("---\nid: arch-rules\n")


def test_implements_document_appended_to_both_bundles(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build(repo_root, "specs/architecture/rules.md")

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    check_interface(field(bundle, "interface"))

    cbundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    check_interface(field(cbundle, "interface"))


def test_missing_implements_document_raises(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build(repo_root, "specs/architecture/missing.md")

    with pytest.raises(spec_bundle_assembler.PreconditionFailure):
        spec_bundle_assembler.assemble("comp-foo", repo_root)