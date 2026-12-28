# hotdocs-criterion: sha256:04d2e577cd0426382ec84c1b38446a8f75e4e55a55fdd8a49bd76e38c6f8d182
import importlib.util
import sys
from collections.abc import Mapping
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


def test_dependency_interfaces_holds_only_dependency_interface(tmp_path):
    repo_root = tmp_path
    files = {}
    files.update(component_files("foo", purpose="Foo doubles a number for its dependents."))
    files.update(component_files("baz", depends_on="[comp-foo]", purpose="Baz uses foo."))
    write_fixture(repo_root, files)
    _lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble_criterion("comp-baz", "AC-BAZ-001", repo_root)
    deps = field(bundle, "dependency_interfaces")
    assert isinstance(deps, Mapping)
    assert "comp-foo" in deps
    value = deps["comp-foo"]
    assert isinstance(value, str)

    foo_base = "specs/components/foo/"
    interface_texts = [text for rel, text in files.items()
                       if rel.startswith(foo_base + "interface/")]
    assert interface_texts
    for text in interface_texts:
        assert text.strip() in value

    interface_lines = set()
    for text in interface_texts:
        interface_lines.update(line.strip() for line in text.splitlines())

    excluded_texts = [text for rel, text in files.items()
                      if rel == foo_base + "component.md"
                      or rel.startswith(foo_base + "requirements/")
                      or rel == foo_base + "constraints.md"]
    unique_lines = set()
    for text in excluded_texts:
        for line in text.splitlines():
            stripped = line.strip()
            if stripped and stripped not in interface_lines:
                unique_lines.add(stripped)
    assert unique_lines

    value_lines = {line.strip() for line in value.splitlines()}
    leaked = sorted(unique_lines & value_lines)
    assert leaked == [], leaked


def test_no_depends_on_gives_empty_mapping(tmp_path):
    repo_root = tmp_path
    write_fixture(repo_root, component_files("foo"))
    _lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    deps = field(bundle, "dependency_interfaces")
    assert deps is not None
    assert isinstance(deps, Mapping)
    assert dict(deps) == {}