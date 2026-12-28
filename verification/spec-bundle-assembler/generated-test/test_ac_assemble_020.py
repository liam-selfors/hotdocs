# hotdocs-criterion: sha256:fc9723ba89e2df15c4325320d5f4da77bed0f8bbb6b55467136111ed3780b14a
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


APP_JS_MD = "# app.js\n\n```\nexport function double(x)\n```\n"


def _gen_dir():
    return next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")


def _tool_root():
    return _gen_dir().parent


def _assert_lint_clean(repo_root):
    gen = _gen_dir()
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_tool_adapter_guidance_appended_to_both_bundles(tmp_path):
    repo_root = tmp_path / "repo"
    files = component_files("foo", extra_frontmatter="assets: [javascript:static/app.js]\n")
    files["specs/components/foo/interface/assets/app.js.md"] = APP_JS_MD
    write_fixture(repo_root, files)
    assert not (repo_root / "gen" / "kind-javascript").exists()
    _assert_lint_clean(repo_root)

    adapter_path = _tool_root() / "gen" / "kind-javascript" / "kind_javascript.py"
    adapter = load_module(adapter_path, "kind_javascript")
    guide = adapter.guidance()
    g = guide["generator"].strip()
    t = guide["test_author"].strip()

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    interface = field(bundle, "interface")
    assert interface.endswith("\n\n## Asset kind: javascript\n\n" + g)

    cbundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert field(cbundle, "testing") == "\n## Asset kind: javascript\n\n" + t


def _nokind_files():
    files = component_files(
        "foo",
        depends_on="[comp-kind-nokind]",
        extra_frontmatter="assets: [nokind:static/app.js]\n",
    )
    files["specs/components/foo/interface/assets/app.js.md"] = APP_JS_MD

    sections = [
        "Layout",
        "Environment",
        "Surface",
        "Running criteria",
        "Strength check",
        "Test author guidance",
        "Generator guidance",
    ]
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

    kind_files = component_files("kind-nokind")
    for rel, text in kind_files.items():
        rel = rel.replace("R-KIND-NOKIND-001", "R-KNK-001").replace("AC-KIND-NOKIND-001", "AC-KNK-001")
        text = (
            text.replace("R-KIND-NOKIND-001", "R-KNK-001")
            .replace("AC-KIND-NOKIND-001", "AC-KNK-001")
            .replace("Kind-nokind", "Kind nokind")
        )
        files[rel] = text
    return files


def test_kind_without_adapter_raises_precondition_failure(tmp_path):
    repo_root = tmp_path / "repo"
    write_fixture(repo_root, _nokind_files())
    assert not (repo_root / "gen" / "kind-nokind").exists()
    assert not (_tool_root() / "gen" / "kind-nokind").exists()
    _assert_lint_clean(repo_root)

    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert str(excinfo.value) == "unknown asset kind: nokind"