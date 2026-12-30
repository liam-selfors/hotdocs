# hotdocs-criterion: sha256:eeb70b2f6db3f6f855180405a0a9bdfae00d19b8be6f27a6b39a6c2a75e7d82b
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


def test_dependency_interfaces_hold_only_interface_content(tmp_path):
    repo_root = tmp_path
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)

    _lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-baz", repo_root)
    deps = field(bundle, "dependency_interfaces")

    assert set(deps.keys()) == {"comp-foo"}
    foo_interface = deps["comp-foo"]
    assert isinstance(foo_interface, str)

    # It contains the dependency's interface/ content, and only that.
    assert "foo(x: int) -> int" in foo_interface
    assert foo_interface.strip() == "# Library\n\n```\nfoo(x: int) -> int\n```"

    # Never any part of its component.md.
    assert "id: comp-foo" not in foo_interface
    assert "source_path" not in foo_interface
    assert "## Purpose" not in foo_interface
    assert "Foo doubles a number." not in foo_interface
    assert "# Foo" not in foo_interface

    # Never its requirements/.
    assert "R-FOO-001" not in foo_interface
    assert "MUST return" not in foo_interface

    # Never its constraints.md.
    assert "# Constraints" not in foo_interface
    assert "None." not in foo_interface