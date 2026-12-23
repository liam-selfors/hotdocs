# hotdocs-criterion: sha256:0078251f4bd2252d900714cd8d73802784449e4c9bf2688b3b420e6b4f7b7f16
"""AC-ASSEMBLE-017: with no <repo_root>/gen/ at all, assemble and
assemble_criterion fall back to the tool root's spec-linter and
graph-query-engine (R-ASSEMBLE-015) and never create repo_root/gen."""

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


def _tool_gen():
    return next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")


def _has_module(base, module_name):
    return (base / (module_name + ".py")).is_file() or (base / module_name / "__init__.py").is_file()


def test_ac_assemble_017_falls_back_to_tool_root_without_gen(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root, component_files("foo"))

    assert not (repo_root / "gen").exists()

    gen = _tool_gen()
    assert _has_module(gen / "spec-linter", "spec_linter")
    assert _has_module(gen / "graph-query-engine", "graph_query_engine")

    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    assert not (repo_root / "gen").exists()

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert field(bundle, "component_id") == "comp-foo"
    assert "`foo(x)` MUST return `2 * x`" in field(bundle, "spec")
    assert "foo(x: int) -> int" in field(bundle, "interface")
    assert "Foo" in field(bundle, "glossary")

    crit = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert field(crit, "component_id") == "comp-foo"
    assert field(crit, "criterion_id") == "AC-FOO-001"
    assert field(crit, "covers") == "R-FOO-001"
    assert "When foo(x) is called" in field(crit, "criterion_text")
    assert "`foo(x)` MUST return `2 * x`" in field(crit, "requirement_text")
    assert "foo(x: int) -> int" in field(crit, "interface")

    assert not (repo_root / "gen").exists()