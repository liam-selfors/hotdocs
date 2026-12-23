# hotdocs-criterion: sha256:22b204d0564a2b651a56f06d9c19e65392e36ccc21bad436e738507f5417be12
"""AC-ASSEMBLE-026: context_interfaces add dependency_interfaces entries to a
CriterionBundle, after the direct dependencies, but never to a SpecBundle."""

import importlib.util
import sys
from pathlib import Path

import spec_bundle_assembler


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def load_spec_linter():
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


LOW_LINE = "Returns `low_word`."


def build_corpus(repo_root):
    files = {}
    low = component_files("low")
    low["specs/components/low/interface/library.md"] = (
        "# Library\n\n```\nfoo(x: int) -> int\n```\n\n" + LOW_LINE + "\n"
    )
    files.update(low)
    files.update(component_files("mid", depends_on="[comp-low]"))
    files.update(
        component_files(
            "top",
            depends_on="[comp-mid]",
            extra_frontmatter="context_interfaces: [comp-low]\n",
        )
    )
    write_fixture(repo_root, files)


def test_ac_assemble_026(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    criterion_bundle = spec_bundle_assembler.assemble_criterion("comp-top", "AC-TOP-001", repo_root)
    deps = field(criterion_bundle, "dependency_interfaces")
    assert list(deps.keys()) == ["comp-mid", "comp-low"]
    assert LOW_LINE in deps["comp-low"]

    spec_bundle = spec_bundle_assembler.assemble("comp-top", repo_root=repo_root, mode="cold")
    spec_deps = field(spec_bundle, "dependency_interfaces")
    assert "comp-low" not in spec_deps