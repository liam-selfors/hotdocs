# hotdocs-criterion: sha256:c72ababdb5f8512ed202f072aefeb4e51714cf0258f2ea16539e66ac2eeb5d47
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


def lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def bar_library(type_name):
    return "# Library\n\n```\nfoo(x: int) -> " + type_name + "\n```\n"


def build(repo_root, type_name, owners):
    """owners: dict slug -> data file text for interface/data/<type_name>.md"""
    files = {}
    files.update(component_files("bar"))
    files["specs/components/bar/interface/library.md"] = bar_library(type_name)
    for slug, text in owners.items():
        files.update(component_files(slug))
        files["specs/components/" + slug + "/interface/data/" + type_name + ".md"] = text
    files.update(component_files("app", depends_on="[comp-bar]"))
    write_fixture(repo_root, files)
    lint_clean(repo_root)
    bundle = spec_bundle_assembler.assemble_criterion("comp-app", "AC-APP-001", repo_root)
    deps = field(bundle, "dependency_interfaces")
    assert "comp-bar" in deps
    return deps["comp-bar"]


def test_resolved_type_appended_with_owner_label(tmp_path):
    repo_root = tmp_path
    widget_body = "Widget body: a widget carries a name and a size."
    widget_text = "# `Widget`\n\n" + widget_body + "\n"
    entry = build(repo_root, "Widget", {"baz": widget_text})

    own = bar_library("Widget").strip()
    assert own in entry
    assert widget_body in entry
    own_at = entry.index(own)
    body_at = entry.index(widget_body)
    assert own_at < body_at

    # A clearly labeled heading naming the type and its real owner, comp-baz,
    # between bar's own content and Widget's content.
    between = entry[own_at + len(own):body_at]
    label_lines = [
        line for line in between.splitlines()
        if "Widget" in line and "comp-baz" in line
    ]
    assert label_lines, "no label naming Widget and comp-baz: " + repr(between)


def test_unresolved_type_not_fabricated(tmp_path):
    repo_root = tmp_path
    entry = build(repo_root, "Gadget", {})

    own = bar_library("Gadget").strip()
    assert own in entry
    # Gadget appears only where bar's own text names it.
    assert entry.count("Gadget") == own.count("Gadget")
    assert "owned by" not in entry
    remainder = entry.replace(own, "", 1)
    assert "comp-" not in remainder


def test_ambiguous_type_skipped(tmp_path):
    repo_root = tmp_path
    baz_body = "Gizmo as baz documents it."
    qux_body = "Gizmo as qux documents it."
    entry = build(
        repo_root,
        "Gizmo",
        {
            "baz": "# `Gizmo`\n\n" + baz_body + "\n",
            "qux": "# `Gizmo`\n\n" + qux_body + "\n",
        },
    )

    own = bar_library("Gizmo").strip()
    assert own in entry
    assert baz_body not in entry
    assert qux_body not in entry
    assert entry.count("Gizmo") == own.count("Gizmo")
    assert "comp-baz" not in entry
    assert "comp-qux" not in entry