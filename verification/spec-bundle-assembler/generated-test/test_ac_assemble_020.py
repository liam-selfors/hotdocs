# hotdocs-criterion: sha256:93a3ed62a02af908150d4592d9fc08bde6d7a0940b2ed733c84d8d121cfae6a7
import importlib.util
import sys
from pathlib import Path

import pytest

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


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def tool_gen():
    return next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")


def lint_clean(repo_root):
    gen = tool_gen()
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


APP_JS_MD = "# app.js\n\n```\nexport function double(x)\n```\n"


def test_tool_adapter_guidance_is_appended(tmp_path):
    repo_root = tmp_path / "repo"
    files = component_files("foo", extra_frontmatter="assets: [javascript:static/app.js]\n")
    files["specs/components/foo/interface/assets/app.js.md"] = APP_JS_MD
    write_fixture(repo_root, files)
    assert not (repo_root / "gen" / "kind-javascript").exists()
    lint_clean(repo_root)

    adapter_path = tool_gen() / "kind-javascript" / "kind_javascript.py"
    adapter = load_module(adapter_path, "kind_javascript")
    guide = adapter.guidance()
    G = guide["generator"].strip()
    T = guide["test_author"].strip()

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    interface = field(bundle, "interface")
    assert interface.endswith("\n\n## Asset kind: javascript\n\n" + G)

    cbundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert field(cbundle, "testing") == "\n## Asset kind: javascript\n\n" + T


def test_project_kind_without_adapter_raises(tmp_path):
    repo_root = tmp_path / "repo"
    files = component_files(
        "foo",
        depends_on="[comp-kind-nokind]",
        extra_frontmatter="assets: [nokind:static/app.js]\n",
    )
    files["specs/components/foo/interface/assets/app.js.md"] = APP_JS_MD

    sections = ["Layout", "Environment", "Surface", "Running criteria",
                "Strength check", "Test author guidance", "Generator guidance"]
    definition = (
        "---\n"
        "id: kind-nokind\n"
        "title: Asset kind nokind\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Asset kind nokind\n"
        "\n"
    )
    for name in sections:
        definition += "## " + name + "\n\n" + name + " text.\n\n"
    files["specs/architecture/asset-kind-nokind.md"] = definition

    kbase = "specs/components/kind-nokind/"
    files[kbase + "component.md"] = (
        "---\n"
        "id: comp-kind-nokind\n"
        "title: Kind nokind\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "sealed: true\n"
        "source_path: legacy/kind-nokind/\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Kind nokind\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo doubles a number.\n"
    )
    files[kbase + "requirements/R-KJS-001.md"] = (
        "# R-KJS-001\n"
        "\n"
        "**R-KJS-001** — `foo(x)` MUST return `2 * x`.\n"
    )
    files[kbase + "acceptance/AC-KJS-001.md"] = (
        "# AC-KJS-001\n"
        "\n"
        "Covers: R-KJS-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = 2\n"
        "When foo(x) is called\n"
        "Then it returns 4\n"
        "```\n"
    )
    files[kbase + "interface/library.md"] = "# Library\n\n```\nfoo(x: int) -> int\n```\n"
    files[kbase + "constraints.md"] = "# Constraints\n\nNone.\n"

    write_fixture(repo_root, files)
    assert not (repo_root / "gen" / "kind-nokind").exists()
    assert not (tool_gen() / "kind-nokind").exists()
    lint_clean(repo_root)

    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert str(excinfo.value) == "unknown asset kind: nokind"