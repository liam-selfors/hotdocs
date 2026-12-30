# hotdocs-criterion: sha256:d9e4f7bc82e51687e02adcd7ef27dd5755999e67832fa7b38ba695fd1e6fa695
import dataclasses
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


def lint_fixture(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def field_names(bundle):
    if dataclasses.is_dataclass(bundle):
        return [f.name for f in dataclasses.fields(bundle)]
    return list(bundle.keys())


def all_strings(value):
    out = []
    if value is None:
        return out
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        for k, v in value.items():
            out.append(str(k))
            out.extend(all_strings(v))
    elif isinstance(value, (list, tuple, set)):
        for v in value:
            out.extend(all_strings(v))
    else:
        out.append(str(value))
    return out


def test_ac_assemble_001_cold_bundle_has_spec_interface_constraints_and_no_acceptance(tmp_path):
    repo_root = tmp_path
    write_fixture(repo_root, component_files("foo"))
    lint_fixture(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root, mode="cold")

    assert field(bundle, "component_id") == "comp-foo"

    spec = field(bundle, "spec")
    assert isinstance(spec, str)
    assert "Foo doubles a number." in spec
    assert "## Purpose" in spec
    assert "`foo(x)` MUST return `2 * x`." in spec
    assert "R-FOO-001" in spec

    interface = field(bundle, "interface")
    assert isinstance(interface, str)
    assert "foo(x: int) -> int" in interface
    assert "# Library" in interface

    constraints = field(bundle, "constraints")
    assert isinstance(constraints, str)
    assert "# Constraints" in constraints
    assert "None." in constraints

    assert field(bundle, "hint_code") is None

    names = field_names(bundle)
    for name in names:
        assert "acceptance" not in name.lower()
        assert "criteri" not in name.lower()

    acceptance_markers = [
        "AC-FOO-001",
        "Given x = 2",
        "When foo(x) is called",
        "Then it returns 4",
        "Kind: generated-test",
        "Covers: R-FOO-001",
    ]
    for name in names:
        for text in all_strings(field(bundle, name)):
            for marker in acceptance_markers:
                assert marker not in text, (name, marker)