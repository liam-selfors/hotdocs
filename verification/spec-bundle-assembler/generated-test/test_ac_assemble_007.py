# hotdocs-criterion: sha256:85735a362c889050ee89486f65ad54107faf1207b5826e0a5c133f9667721080
import hashlib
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


def _lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


FOO_CODE = b"def foo(x): return 2 * x\n"


def _build(repo_root):
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("bar", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    code = repo_root / "legacy" / "foo" / "foo.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_bytes(FOO_CODE)


def _expected_hash(repo_root, mode="cold"):
    # Paths the bundle reads for comp-bar in cold mode (R-ASSEMBLE-007).
    # None of the component.md files here has a section that is cut:
    # bar's has only Purpose, and foo's keeps Purpose.
    paths = [
        "specs/components/bar/component.md",
        "specs/components/bar/constraints.md",
        "specs/components/bar/requirements/R-BAR-001.md",
        "specs/components/bar/interface/library.md",
        "specs/components/bar/acceptance/AC-BAR-001.md",
        "specs/components/foo/component.md",
        "specs/components/foo/interface/library.md",
        "legacy/foo/foo.py",
        "specs/glossary.md",
    ]
    stream = mode.encode("utf-8") + b"\0"
    for rel in sorted(set(paths)):
        stream += rel.encode("utf-8") + b"\0" + (repo_root / rel).read_bytes() + b"\0"
    return "sha256:" + hashlib.sha256(stream).hexdigest()


def test_spec_bundle_hash_matches_defined_stream(tmp_path):
    repo_root = tmp_path
    _build(repo_root)
    _lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-bar", repo_root, "cold")
    assert field(bundle, "spec_bundle_hash") == _expected_hash(repo_root)


def test_manifest_in_code_directory_does_not_change_hash(tmp_path):
    repo_root = tmp_path
    _build(repo_root)
    _lint_clean(repo_root)

    first = field(spec_bundle_assembler.assemble("comp-bar", repo_root, "cold"), "spec_bundle_hash")
    (repo_root / "legacy" / "foo" / ".provenance.json").write_text(
        '{"anything": "at all"}\n', encoding="utf-8"
    )
    second = field(spec_bundle_assembler.assemble("comp-bar", repo_root, "cold"), "spec_bundle_hash")
    assert second == first


def test_dependency_code_change_changes_hash(tmp_path):
    repo_root = tmp_path
    _build(repo_root)
    _lint_clean(repo_root)

    first = field(spec_bundle_assembler.assemble("comp-bar", repo_root, "cold"), "spec_bundle_hash")
    code = repo_root / "legacy" / "foo" / "foo.py"
    code.write_bytes(FOO_CODE + b"# an added line\n")
    second = field(spec_bundle_assembler.assemble("comp-bar", repo_root, "cold"), "spec_bundle_hash")
    assert second != first