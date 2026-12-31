# hotdocs-criterion: sha256:e49fe03eebedb1ba5845bf4558d2866c45fc9d6c9ca4afe046b8e5023150e946
# AC-ASSEMBLE-024: test drivers' test author guidance reaches CriterionBundle.testing
# only, and a declared driver with no adapter is refused.
import dataclasses
import importlib.util
import json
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


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def assert_lints_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def bundle_text(bundle):
    if dataclasses.is_dataclass(bundle):
        values = {f.name: getattr(bundle, f.name) for f in dataclasses.fields(bundle)}
    else:
        values = dict(bundle)
    return json.dumps(values, default=str, ensure_ascii=False) + "\n" + repr(bundle)


def test_driver_guidance_appended_to_testing_only(tmp_path):
    repo_root = tmp_path / "repo"
    write_fixture(repo_root, component_files("foo", extra_frontmatter="drivers: [fake]\n"))
    adapter = repo_root / "gen" / "driver-fake" / "driver_fake.py"
    adapter.parent.mkdir(parents=True, exist_ok=True)
    adapter.write_text(
        "def guidance():\n"
        "    return {\"test_author\": " + repr("  Fake driver text.  ") + "}\n",
        encoding="utf-8",
    )
    assert_lints_clean(repo_root)

    criterion = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    testing = field(criterion, "testing")
    assert testing.endswith("\n## Test driver: fake\n\nFake driver text."), repr(testing)

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert "Fake driver text." not in bundle_text(bundle)


def test_driver_without_adapter_raises(tmp_path):
    repo_root = tmp_path / "repo"
    files = {}
    files.update(component_files("driver-nodrv"))
    files.update(component_files(
        "foo",
        depends_on="[comp-driver-nodrv]",
        extra_frontmatter="drivers: [nodrv]\n",
    ))
    files["specs/architecture/test-driver-nodrv.md"] = (
        "---\n"
        "id: test-driver-nodrv\n"
        "title: Test driver nodrv\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Test driver nodrv\n"
        "\n"
        "Any text.\n"
    )
    write_fixture(repo_root, files)
    assert not (repo_root / "gen" / "driver-nodrv").exists()
    assert_lints_clean(repo_root)

    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert str(excinfo.value) == "unknown test driver: nodrv"