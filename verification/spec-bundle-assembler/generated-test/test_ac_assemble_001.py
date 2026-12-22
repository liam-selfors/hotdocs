# hotdocs-criterion: sha256:c06c76bf79410894f8ae128b568ff1a0f6c747a8a9791534c16a23210c4d00d8
import dataclasses
import importlib.util
import json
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


def _lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def _field_names(bundle):
    if isinstance(bundle, dict):
        return list(bundle.keys())
    if dataclasses.is_dataclass(bundle):
        return [f.name for f in dataclasses.fields(bundle)]
    return [n for n in dir(bundle) if not n.startswith("_")]


def test_ac_assemble_001_cold_bundle_has_spec_interface_constraints_and_no_acceptance(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root, component_files("foo"))

    # The component has every part the criterion names.
    comp_dir = repo_root / "specs" / "components" / "foo"
    assert (comp_dir / "component.md").is_file()
    assert (comp_dir / "requirements").is_dir()
    assert (comp_dir / "interface").is_dir()
    assert (comp_dir / "constraints.md").is_file()
    assert (comp_dir / "acceptance").is_dir()

    _lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root, mode="cold")

    # Spec: component.md body plus requirements/ content.
    spec_text = field(bundle, "spec")
    assert isinstance(spec_text, str)
    assert "Foo doubles a number." in spec_text
    assert "`foo(x)` MUST return `2 * x`." in spec_text

    # Interface content.
    interface_text = field(bundle, "interface")
    assert isinstance(interface_text, str)
    assert "foo(x: int) -> int" in interface_text

    # Constraints content.
    constraints_text = field(bundle, "constraints")
    assert isinstance(constraints_text, str)
    assert "None." in constraints_text

    # No field derived from acceptance/: no field named for it ...
    for name in _field_names(bundle):
        assert "acceptance" not in name.lower(), name
        assert "criterion" not in name.lower(), name

    # ... and no acceptance content anywhere in the bundle.
    values = {name: field(bundle, name) for name in [
        "component_id", "spec_bundle_hash", "spec", "interface", "constraints",
        "dependency_interfaces", "dependency_context", "dependency_usage",
        "vars", "glossary", "hint_code", "spec_bundle_parts",
    ]}
    dumped = json.dumps(values, default=str, ensure_ascii=False)
    for marker in ("AC-FOO-001", "Then it returns 4", "Given x = 2",
                   "When foo(x) is called", "Kind: generated-test", "Covers: R-FOO-001"):
        assert marker not in dumped, marker

    # Cold mode carries no hint code.
    assert field(bundle, "hint_code") is None