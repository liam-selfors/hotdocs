# hotdocs-criterion: sha256:af03fd868ef7c0375523ea87f3f15c817617efee113308ec3bd20c1179827e33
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


def build(repo_root, bar_library, data_files):
    files = {}
    files.update(component_files("app", depends_on="[comp-bar]"))
    files.update(component_files("bar"))
    files["specs/components/bar/interface/library.md"] = bar_library
    files.update(component_files("baz"))
    files.update(component_files("qux"))
    files.update(data_files)
    write_fixture(repo_root, files)
    lint_clean(repo_root)


def bar_entry(repo_root):
    bundle = spec_bundle_assembler.assemble_criterion("comp-app", "AC-APP-001", repo_root)
    deps = field(bundle, "dependency_interfaces")
    assert "comp-bar" in deps
    return deps["comp-bar"]


def test_named_type_owned_elsewhere_is_appended_with_owner_label(tmp_path):
    repo_root = tmp_path
    bar_library = "# Library\n\n```\nbar_get(key: str) -> Widget\n```\n"
    widget_body = "A widget record holding colour_hex_marker."
    build(repo_root, bar_library, {
        "specs/components/baz/interface/data/Widget.md": "# `Widget`\n\n" + widget_body + "\n",
    })

    entry = bar_entry(repo_root)

    bar_text = bar_library.strip()
    assert bar_text in entry
    bar_end = entry.index(bar_text) + len(bar_text)
    assert widget_body in entry
    widget_at = entry.index(widget_body)
    assert widget_at > bar_end, "Widget's content must follow comp-bar's own content"

    between = entry[bar_end:widget_at]
    label_lines = [
        line for line in between.splitlines()
        if line.lstrip().startswith("#") and "Widget" in line and "comp-baz" in line
    ]
    assert label_lines, "Widget's content must sit under a heading naming Widget and comp-baz: " + repr(between)
    for line in label_lines:
        assert "comp-bar" not in line


def test_unresolved_name_adds_nothing(tmp_path):
    repo_root = tmp_path
    bar_library = "# Library\n\n```\nbar_get(key: str) -> Gadget\n```\n"
    build(repo_root, bar_library, {})

    entry = bar_entry(repo_root)

    assert entry.strip() == bar_library.strip()
    assert entry.count("Gadget") == 1


def test_ambiguous_name_adds_nothing(tmp_path):
    repo_root = tmp_path
    bar_library = "# Library\n\n```\nbar_get(key: str) -> Gizmo\n```\n"
    build(repo_root, bar_library, {
        "specs/components/baz/interface/data/Gizmo.md": "# `Gizmo`\n\nBaz gizmo body_baz_marker.\n",
        "specs/components/qux/interface/data/Gizmo.md": "# `Gizmo`\n\nQux gizmo body_qux_marker.\n",
    })

    entry = bar_entry(repo_root)

    assert entry.strip() == bar_library.strip()
    assert "body_baz_marker" not in entry
    assert "body_qux_marker" not in entry
    assert "comp-baz" not in entry
    assert "comp-qux" not in entry