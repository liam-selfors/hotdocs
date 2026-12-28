# hotdocs-criterion: sha256:245360c32751920a638cb56887fee7b6fa59506281fc7d026657caf43d50d99b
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


def _has_module(gen, slug):
    base = gen / slug
    module_name = slug.replace("-", "_")
    return (base / (module_name + ".py")).is_file() or (base / module_name / "__init__.py").is_file()


def _lint_clean(repo_root):
    gen = _tool_gen()
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_ac_assemble_017_no_gen_dir_falls_back_to_tool_root(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root, component_files("foo"))
    gen_dir = repo_root / "gen"
    assert not gen_dir.exists()

    # The tool root carries the two dependencies the fallback must find.
    tool_gen = _tool_gen()
    assert _has_module(tool_gen, "spec-linter")
    assert _has_module(tool_gen, "graph-query-engine")

    _lint_clean(repo_root)
    assert not gen_dir.exists()

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert field(bundle, "component_id") == "comp-foo"
    spec_text = field(bundle, "spec")
    assert "R-FOO-001" in spec_text
    assert "MUST return `2 * x`" in spec_text
    assert "foo(x: int) -> int" in field(bundle, "interface")
    assert "None." in field(bundle, "constraints")
    assert "a test term" in field(bundle, "glossary")
    assert field(bundle, "spec_bundle_hash").startswith("sha256:")
    assert not gen_dir.exists()

    cbundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert field(cbundle, "component_id") == "comp-foo"
    assert field(cbundle, "criterion_id") == "AC-FOO-001"
    assert field(cbundle, "covers") == "R-FOO-001"
    assert "Given x = 2" in field(cbundle, "criterion_text")
    assert "Then it returns 4" in field(cbundle, "criterion_text")
    assert "MUST return `2 * x`" in field(cbundle, "requirement_text")
    assert "foo(x: int) -> int" in field(cbundle, "interface")
    assert "a test term" in field(cbundle, "glossary")

    assert not gen_dir.exists()