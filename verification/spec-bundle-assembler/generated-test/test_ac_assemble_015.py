# hotdocs-criterion: sha256:b1140cbbdd3c34fe3093d5bff7bd0fbd22e6e67a08975757ded5667591d302c5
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


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def build(repo_root, bar_library, owners):
    """foo depends on bar; each (slug, type_name, body) in owners owns that data type."""
    files = {}
    files.update(component_files("foo", depends_on="[comp-bar]"))
    bar = component_files("bar")
    bar["specs/components/bar/interface/library.md"] = bar_library
    files.update(bar)
    for slug, type_name, body in owners:
        comp = component_files(slug)
        comp["specs/components/" + slug + "/interface/data/" + type_name + ".md"] = body
        files.update(comp)
    write_fixture(repo_root, files)
    assert_lint_clean(repo_root)


def bar_entry(repo_root):
    bundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    deps = field(bundle, "dependency_interfaces")
    assert "comp-bar" in deps
    return deps["comp-bar"]


def test_type_owned_elsewhere_is_appended_under_labeled_heading(tmp_path):
    repo_root = tmp_path
    bar_library = "# Library\n\n```\nbar_make() -> Widget\n```\n"
    widget_body = "# `Widget`\n\nwidget_body_marker: a widget has a size.\n"
    build(repo_root, bar_library, [("baz", "Widget", widget_body)])

    entry = bar_entry(repo_root)

    own = bar_library.strip()
    assert own in entry
    assert "widget_body_marker: a widget has a size." in entry

    own_index = entry.index(own)
    body_index = entry.index("widget_body_marker")
    assert own_index < body_index

    heading_positions = []
    offset = 0
    for line in entry.split("\n"):
        if line.lstrip().startswith("#") and "Widget" in line and "comp-baz" in line:
            heading_positions.append(offset)
        offset += len(line) + 1
    assert heading_positions, "no heading naming Widget and its owner comp-baz in: " + repr(entry)
    assert any(own_index + len(own) <= pos < body_index for pos in heading_positions)


def test_unresolved_type_name_is_skipped(tmp_path):
    repo_root = tmp_path
    bar_library = "# Library\n\n```\nbar_make() -> Gadget\n```\n"
    build(repo_root, bar_library, [])

    entry = bar_entry(repo_root)

    assert entry.strip() == bar_library.strip()


def test_ambiguous_type_name_is_skipped(tmp_path):
    repo_root = tmp_path
    bar_library = "# Library\n\n```\nbar_make() -> Gizmo\n```\n"
    build(
        repo_root,
        bar_library,
        [
            ("baz", "Gizmo", "# `Gizmo`\n\ngizmo_from_baz_marker: one gizmo.\n"),
            ("qux", "Gizmo", "# `Gizmo`\n\ngizmo_from_qux_marker: another gizmo.\n"),
        ],
    )

    entry = bar_entry(repo_root)

    assert entry.strip() == bar_library.strip()
    assert "gizmo_from_baz_marker" not in entry
    assert "gizmo_from_qux_marker" not in entry