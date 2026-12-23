# hotdocs-criterion: sha256:660f54bfca33ea4fd751c89bbdc2815acf26fb85386d5fcec4d9ce4825d6b247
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


def _gen_dir():
    return next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")


def _lint_clean(repo_root):
    gen = _gen_dir()
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


ASSET_INTERFACE = "# app.js\n\n```\nexport function double(x)\n```\n"


def test_tool_adapter_guidance_appended(tmp_path):
    repo_root = tmp_path / "repo"
    files = component_files("foo", extra_frontmatter="assets: [javascript:static/app.js]\n")
    files["specs/components/foo/interface/assets/app.js.md"] = ASSET_INTERFACE
    write_fixture(repo_root, files)
    assert not (repo_root / "gen" / "kind-javascript").exists()
    _lint_clean(repo_root)

    tool_root = _gen_dir().parent
    adapter_path = tool_root / "gen" / "kind-javascript" / "kind_javascript.py"
    adapter = load_module(adapter_path, "kind_javascript")
    guide = adapter.guidance()
    G = guide["generator"].strip()
    T = guide["test_author"].strip()

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    crit = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)

    interface = field(bundle, "interface")
    assert interface.endswith("\n\n## Asset kind: javascript\n\n" + G)
    assert field(crit, "testing") == "\n## Asset kind: javascript\n\n" + T


def _definition_doc(kind):
    text = (
        "---\n"
        "id: kind-" + kind + "\n"
        "title: Asset kind " + kind + "\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Asset kind " + kind + "\n"
        "\n"
    )
    for name in ["Layout", "Environment", "Surface", "Running criteria",
                 "Strength check", "Test author guidance", "Generator guidance"]:
        text += "## " + name + "\n\n" + name + " text.\n\n"
    return text


def test_kind_without_adapter_is_precondition_failure(tmp_path):
    repo_root = tmp_path / "repo"
    files = component_files(
        "foo",
        depends_on="[comp-kind-nokind]",
        extra_frontmatter="assets: [nokind:static/app.js]\n",
    )
    files["specs/components/foo/interface/assets/app.js.md"] = ASSET_INTERFACE
    files["specs/architecture/asset-kind-nokind.md"] = _definition_doc("nokind")

    adapter_files = component_files("kind-nokind")
    for rel, text in adapter_files.items():
        rel = rel.replace("KIND-NOKIND", "KNK")
        text = text.replace("KIND-NOKIND", "KNK").replace("Kind-nokind", "Kind nokind")
        files[rel] = text
    write_fixture(repo_root, files)

    assert not (repo_root / "gen" / "kind-nokind").exists()
    assert not (_gen_dir() / "kind-nokind").exists()
    _lint_clean(repo_root)

    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert str(excinfo.value) == "unknown asset kind: nokind"