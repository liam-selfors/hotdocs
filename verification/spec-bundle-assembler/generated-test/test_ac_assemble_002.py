# hotdocs-criterion: sha256:e3cc4646393e6eb36a263ab27246367b1c39e1cd0ef70c8410fb060226be9c8c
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


INTERFACE_MARK = "zqxinterfacemark"
PURPOSE_MARK = "zqxpurposemark"
REQUIREMENT_MARK = "zqxrequirementmark"
CONSTRAINT_MARK = "zqxconstraintmark"


def test_ac_assemble_002(tmp_path):
    repo_root = tmp_path / "repo"
    foo = component_files("foo", purpose="Foo doubles a number, " + PURPOSE_MARK + ".")
    base = "specs/components/foo/"
    foo[base + "interface/library.md"] = (
        foo[base + "interface/library.md"] + "\nThe " + INTERFACE_MARK + " function is pure.\n"
    )
    foo[base + "requirements/R-FOO-001.md"] = (
        foo[base + "requirements/R-FOO-001.md"] + "\nThe " + REQUIREMENT_MARK + " applies.\n"
    )
    foo[base + "constraints.md"] = (
        "# Constraints\n\nNone beyond " + CONSTRAINT_MARK + ".\n"
    )
    files = dict(foo)
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)

    _lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-baz", repo_root)
    deps = field(bundle, "dependency_interfaces")

    assert set(deps.keys()) == {"comp-foo"}
    text = deps["comp-foo"]
    assert isinstance(text, str)

    # Only the dependency's interface/ content.
    assert INTERFACE_MARK in text
    assert "foo(x: int) -> int" in text

    # Never its component.md (frontmatter, title or Purpose).
    assert PURPOSE_MARK not in text
    assert "## Purpose" not in text
    assert "source_path" not in text
    assert "sealed:" not in text
    assert "id: comp-foo" not in text

    # Never its requirements/.
    assert REQUIREMENT_MARK not in text
    assert "R-FOO-001" not in text
    assert "MUST return" not in text

    # Never its constraints.md.
    assert CONSTRAINT_MARK not in text
    assert "# Constraints" not in text