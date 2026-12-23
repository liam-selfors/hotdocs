# hotdocs-criterion: sha256:4a07b799ad42b8c769bf2d74f8edf964012e2770dc87ebd4e2191b0b94a0881c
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


def lint_fixture(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


GEN_MARKER = "GENMARKERZQ5521"
OTHER_REQ_MARKER = "OTHERREQMARKERZQ7713"
CONSTRAINTS_MARKER = "CONSTRAINTMARKERZQ9902"

KNOWN_FIELDS = [
    "component_id",
    "criterion_id",
    "covers",
    "criterion_text",
    "requirement_text",
    "interface",
    "glossary",
    "dependency_interfaces",
    "testing",
    "fixtures",
]


def bundle_field_names(bundle):
    names = []
    if dataclasses.is_dataclass(bundle):
        names = [f.name for f in dataclasses.fields(bundle)]
    elif isinstance(bundle, dict):
        names = list(bundle.keys())
    for name in KNOWN_FIELDS:
        if name not in names:
            names.append(name)
    return names


def as_text(value):
    if isinstance(value, str):
        return value
    return json.dumps(value, default=str, ensure_ascii=False)


def test_ac_assemble_009(tmp_path):
    repo_root = tmp_path / "repo"
    files = component_files("foo")
    files["specs/components/foo/constraints.md"] = (
        "# Constraints\n\n" + CONSTRAINTS_MARKER + " must be honored.\n"
    )
    files["specs/components/foo/requirements/R-FOO-002.md"] = (
        "# R-FOO-002\n"
        "\n"
        "**R-FOO-002** — `foo(x)` MUST log " + OTHER_REQ_MARKER + ".\n"
    )
    files["specs/components/foo/acceptance/AC-FOO-002.md"] = (
        "# AC-FOO-002\n"
        "\n"
        "Covers: R-FOO-002\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = 3\n"
        "When foo(x) is called\n"
        "Then the log is written\n"
        "```\n"
    )
    write_fixture(repo_root, files)

    gen_dir = repo_root / "gen" / "foo"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "foo.py").write_text(
        "# " + GEN_MARKER + "\n"
        "def foo(x):\n"
        "    return 2 * x  # " + GEN_MARKER + "\n",
        encoding="utf-8",
    )

    lint_fixture(repo_root)

    bundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)

    assert field(bundle, "criterion_id") == "AC-FOO-001"
    assert field(bundle, "covers") == "R-FOO-001"

    criterion_text = field(bundle, "criterion_text")
    assert "Given x = 2" in criterion_text
    assert "When foo(x) is called" in criterion_text
    assert "Then it returns 4" in criterion_text

    requirement_text = field(bundle, "requirement_text")
    assert "`foo(x)` MUST return `2 * x`." in requirement_text

    interface = field(bundle, "interface")
    assert "foo(x: int) -> int" in interface

    glossary = field(bundle, "glossary")
    assert "a test term" in glossary

    for name in bundle_field_names(bundle):
        try:
            value = field(bundle, name)
        except (KeyError, AttributeError):
            continue
        text = as_text(value)
        assert GEN_MARKER not in text, "field " + repr(name) + " carries gen/ content"
        assert OTHER_REQ_MARKER not in text, "field " + repr(name) + " carries another requirement"
        assert CONSTRAINTS_MARKER not in text, "field " + repr(name) + " carries constraints.md"