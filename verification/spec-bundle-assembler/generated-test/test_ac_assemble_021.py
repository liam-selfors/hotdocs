# hotdocs-criterion: sha256:b5f79168e4b2e7f16b10447e6d3714ab8c1fbc8d3e9817c0f0fb5d2c01b65404
# AC-ASSEMBLE-021: spec_bundle_hash covers the project-kind adapter and the asset interface file.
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


APP_JS_MD = "# app.js\n\n```\nexport function double(x)\n```\n"

SECTIONS = [
    "Layout",
    "Environment",
    "Surface",
    "Running criteria",
    "Strength check",
    "Test author guidance",
    "Generator guidance",
]


def kind_definition():
    text = (
        "---\n"
        "id: kind-javascript\n"
        "title: Asset kind javascript\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Asset kind javascript\n"
        "\n"
    )
    for name in SECTIONS:
        text += "## " + name + "\n\n" + name + " text.\n\n"
    return text


def kind_component_files():
    raw = component_files("kind-javascript")
    files = {}
    for rel, text in raw.items():
        new_rel = rel.replace("KIND-JAVASCRIPT", "KJS")
        new_text = text.replace("KIND-JAVASCRIPT", "KJS")
        new_text = new_text.replace("Kind-javascript", "Kind javascript")
        files[new_rel] = new_text
    return files


def adapter_source(generator_text):
    return (
        "KIND = " + repr("javascript") + "\n"
        "\n"
        "\n"
        "def guidance():\n"
        "    return {" + repr("generator") + ": " + repr(generator_text) + ",\n"
        "            " + repr("test_author") + ": " + repr("Test author guidance text.\n") + "}\n"
    )


def build_project_kind_fixture(repo_root):
    files = {}
    files.update(component_files(
        "foo",
        depends_on="[comp-kind-javascript]",
        extra_frontmatter="assets: [javascript:static/app.js]\n",
    ))
    files["specs/components/foo/interface/assets/app.js.md"] = APP_JS_MD
    files["specs/architecture/asset-kind-javascript.md"] = kind_definition()
    files.update(kind_component_files())
    write_fixture(repo_root, files)
    adapter = repo_root / "gen" / "kind-javascript" / "kind_javascript.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(adapter_source("Generator guidance text.\n"), encoding="utf-8")
    return adapter


def test_ac_assemble_021(tmp_path):
    sys.dont_write_bytecode = True
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    adapter = build_project_kind_fixture(repo_root)
    lint_clean(repo_root)

    # Adapter guidance text changes -> hash changes.
    first = field(spec_bundle_assembler.assemble("comp-foo", repo_root), "spec_bundle_hash")
    source = adapter.read_text(encoding="utf-8")
    assert "Generator guidance text." in source
    adapter.write_text(source.replace("Generator guidance text.", "Other text."), encoding="utf-8")
    second = field(spec_bundle_assembler.assemble("comp-foo", repo_root), "spec_bundle_hash")
    assert isinstance(first, str) and first.startswith("sha256:")
    assert isinstance(second, str) and second.startswith("sha256:")
    assert first != second

    # Asset interface file changes -> hash changes.
    third = field(spec_bundle_assembler.assemble("comp-foo", repo_root), "spec_bundle_hash")
    app_md = repo_root / "specs" / "components" / "foo" / "interface" / "assets" / "app.js.md"
    text = app_md.read_text(encoding="utf-8")
    assert "double" in text
    app_md.write_text(text.replace("double", "triple"), encoding="utf-8")
    lint_clean(repo_root)
    fourth = field(spec_bundle_assembler.assemble("comp-foo", repo_root), "spec_bundle_hash")
    assert third != fourth