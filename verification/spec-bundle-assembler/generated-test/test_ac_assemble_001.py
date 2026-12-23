# hotdocs-criterion: sha256:f7b3f9cfd2d8ec139cf3390db578813db21ec0cdac06009572f70c1fb879fde7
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


def field_names(value):
    if isinstance(value, dict):
        return list(value.keys())
    if dataclasses.is_dataclass(value):
        return [f.name for f in dataclasses.fields(value)]
    return [n for n in vars(value) if not n.startswith("_")]


def all_strings(value):
    out = []
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        for k, v in value.items():
            out.extend(all_strings(k))
            out.extend(all_strings(v))
    elif isinstance(value, (list, tuple, set)):
        for v in value:
            out.extend(all_strings(v))
    return out


def lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_cold_bundle_has_spec_interface_constraints_and_no_acceptance(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root, component_files("foo"))
    lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root, mode="cold")

    spec_text = field(bundle, "spec")
    interface_text = field(bundle, "interface")
    constraints_text = field(bundle, "constraints")

    # spec: component.md body + requirements/ content
    assert isinstance(spec_text, str)
    assert "Foo doubles a number." in spec_text
    assert "`foo(x)` MUST return `2 * x`." in spec_text
    assert "R-FOO-001" in spec_text

    # interface: interface/ content
    assert isinstance(interface_text, str)
    assert "foo(x: int) -> int" in interface_text

    # constraints: constraints.md body
    assert isinstance(constraints_text, str)
    assert "None." in constraints_text

    # cold mode carries no hint code
    assert field(bundle, "hint_code") is None

    # no field named after or derived from acceptance/
    for name in field_names(bundle):
        lowered = name.lower()
        assert "acceptance" not in lowered
        assert "criterion" not in lowered
        assert "criteria" not in lowered

    acceptance_markers = [
        "AC-FOO-001",
        "Then it returns 4",
        "When foo(x) is called",
        "Given x = 2",
        "Kind: generated-test",
        "Covers: R-FOO-001",
    ]
    for name in field_names(bundle):
        for text in all_strings(field(bundle, name)):
            for marker in acceptance_markers:
                assert marker not in text, (name, marker)