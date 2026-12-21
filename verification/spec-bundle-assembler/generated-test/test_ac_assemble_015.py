# hotdocs-criterion: sha256:7c44f7b5828c80be924edd261dd43b5065b654d78fa9ed2a1630289b3ea1e968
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


def heading_lines(text):
    return [line.strip() for line in text.splitlines() if line.lstrip().startswith("#")]


def build_and_assemble(repo_root, bar_library, extra_files):
    files = {}
    files.update(component_files("foo", depends_on="[comp-bar]"))
    bar = component_files("bar")
    bar["specs/components/bar/interface/library.md"] = bar_library
    files.update(bar)
    files.update(extra_files)
    write_fixture(repo_root, files)
    assert_lint_clean(repo_root)
    bundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    deps = field(bundle, "dependency_interfaces")
    assert "comp-bar" in deps
    return deps["comp-bar"]


BAR_SIGNATURE_WIDGET = "bar(w: Widget) -> int"
WIDGET_BODY = "Widget marker sentence: a widget carries a size integer."


def test_type_owned_elsewhere_is_appended_with_owner_label(tmp_path):
    bar_library = "# Library\n\n```\n" + BAR_SIGNATURE_WIDGET + "\n```\n"
    extra = {}
    extra.update(component_files("baz"))
    extra["specs/components/baz/interface/data/Widget.md"] = "# `Widget`\n\n" + WIDGET_BODY + "\n"

    entry = build_and_assemble(tmp_path, bar_library, extra)

    # comp-bar's own interface content is present
    assert BAR_SIGNATURE_WIDGET in entry
    # Widget's own documented content is present
    assert WIDGET_BODY in entry
    own_pos = entry.index(BAR_SIGNATURE_WIDGET)
    widget_pos = entry.index(WIDGET_BODY)
    assert own_pos < widget_pos

    # Clearly labeled as owned by comp-baz: a heading naming Widget and comp-baz,
    # after bar's own content and before Widget's content.
    lines = entry.splitlines()
    label_found = False
    offset = 0
    for line in lines:
        start = offset
        offset += len(line) + 1
        stripped = line.strip()
        if stripped.startswith("#") and "Widget" in stripped and "comp-baz" in stripped:
            if own_pos < start < widget_pos:
                label_found = True
                break
    assert label_found, entry

    # Never presented as owned by comp-bar
    for h in heading_lines(entry):
        if "Widget" in h and "comp-bar" in h:
            assert "comp-baz" in h, h


def test_unresolved_name_gets_no_section(tmp_path):
    signature = "bar(g: Gadget) -> int"
    bar_library = "# Library\n\n```\n" + signature + "\n```\n"

    entry = build_and_assemble(tmp_path, bar_library, {})

    assert signature in entry
    assert entry.count("Gadget") == 1
    own_headings = heading_lines(bar_library)
    for h in heading_lines(entry):
        assert h in own_headings, entry


def test_ambiguous_name_gets_no_section(tmp_path):
    signature = "bar(z: Gizmo) -> int"
    bar_library = "# Library\n\n```\n" + signature + "\n```\n"
    baz_body = "Gizmo from baz marker sentence."
    qux_body = "Gizmo from qux marker sentence."
    extra = {}
    extra.update(component_files("baz"))
    extra.update(component_files("qux"))
    extra["specs/components/baz/interface/data/Gizmo.md"] = "# `Gizmo`\n\n" + baz_body + "\n"
    extra["specs/components/qux/interface/data/Gizmo.md"] = "# `Gizmo`\n\n" + qux_body + "\n"

    entry = build_and_assemble(tmp_path, bar_library, extra)

    assert signature in entry
    assert baz_body not in entry
    assert qux_body not in entry
    assert entry.count("Gizmo") == 1
    assert "comp-baz" not in entry
    assert "comp-qux" not in entry
    own_headings = heading_lines(bar_library)
    for h in heading_lines(entry):
        assert h in own_headings, entry