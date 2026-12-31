# hotdocs-criterion: sha256:764cf268b986becbf3e00295c85dd83706e0b2c6410db7977f04b80081bf886f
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
    return "# Library\n\n```\nbar(w: " + type_name + ") -> int\n```\n"


def data_doc(type_name, description):
    return "# `" + type_name + "`\n\n" + description + "\n"


def build(repo_root, type_name, owners):
    files = {}
    files.update(component_files("app", depends_on="[comp-bar]"))
    files.update(component_files("bar"))
    files["specs/components/bar/interface/library.md"] = bar_library(type_name)
    for slug, description in owners:
        files.update(component_files(slug))
        files["specs/components/" + slug + "/interface/data/" + type_name + ".md"] = data_doc(
            type_name, description
        )
    write_fixture(repo_root, files)
    lint_clean(repo_root)
    bundle = spec_bundle_assembler.assemble_criterion("comp-app", "AC-APP-001", repo_root)
    deps = field(bundle, "dependency_interfaces")
    assert "comp-bar" in deps
    return deps["comp-bar"]


def heading_lines(text):
    return [line for line in text.splitlines() if line.lstrip().startswith("#")]


def test_resolved_type_appended_under_owner_label(tmp_path):
    repo_root = tmp_path / "repo"
    description = "Widget fields: name and size."
    entry = build(repo_root, "Widget", [("baz", description)])

    own = bar_library("Widget").strip()
    assert own in entry
    assert description in entry
    # The type's content follows the dependency's own content.
    assert entry.index(description) > entry.index(own)

    # A clearly labeled heading names the type and its real owner, comp-baz.
    tail = entry[entry.index(own) + len(own):]
    labels = [h for h in heading_lines(tail) if "Widget" in h and "comp-baz" in h]
    assert labels, entry
    label_pos = tail.index(labels[0])
    assert label_pos < tail.index(description)
    # Never labeled as if comp-bar owned it.
    assert not [h for h in heading_lines(tail) if "Widget" in h and "comp-bar" in h]


def test_unresolved_type_leaves_entry_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    entry = build(repo_root, "Gadget", [])

    own = bar_library("Gadget").strip()
    assert entry.strip() == own
    assert not [h for h in heading_lines(entry) if "Gadget" in h and h.strip() != "# Library"]


def test_ambiguous_type_leaves_entry_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    first = "Gizmo as baz describes it."
    second = "Gizmo as qux describes it."
    entry = build(repo_root, "Gizmo", [("baz", first), ("qux", second)])

    own = bar_library("Gizmo").strip()
    assert entry.strip() == own
    assert first not in entry
    assert second not in entry
    assert "comp-baz" not in entry
    assert "comp-qux" not in entry