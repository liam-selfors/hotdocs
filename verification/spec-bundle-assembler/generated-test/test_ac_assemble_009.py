# hotdocs-criterion: sha256:1cac3df79bd125587dc78d76bbce7bc3bab7da0837ed4def4ee62b14c8147167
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


def _load_spec_linter():
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


GEN_MARKER = "GENCODEMARKER7731"
CONSTRAINTS_MARKER = "CONSTRAINTSMARKER4419"
OTHER_REQ_MARKER = "OTHERREQMARKER9902"
OTHER_CRIT_MARKER = "OTHERCRITMARKER5560"


def _build(repo_root):
    files = component_files("foo")
    base = "specs/components/foo/"
    files[base + "constraints.md"] = (
        "# Constraints\n\n" + CONSTRAINTS_MARKER + " must not leak to the test author.\n"
    )
    files[base + "requirements/R-FOO-002.md"] = (
        "# R-FOO-002\n"
        "\n"
        "**R-FOO-002** — `foo(x)` MUST reject negative input, "
        + OTHER_REQ_MARKER + ".\n"
    )
    files[base + "acceptance/AC-FOO-002.md"] = (
        "# AC-FOO-002\n"
        "\n"
        "Covers: R-FOO-002\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = -1 " + OTHER_CRIT_MARKER + "\n"
        "When foo(x) is called\n"
        "Then it raises\n"
        "```\n"
    )
    write_fixture(repo_root, files)
    gen_dir = repo_root / "gen" / "foo"
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "foo.py").write_text(
        "# " + GEN_MARKER + "\n"
        "def foo(x):\n"
        "    return 2 * x\n",
        encoding="utf-8",
    )


def _field_names(bundle):
    if dataclasses.is_dataclass(bundle):
        return [f.name for f in dataclasses.fields(bundle)]
    return list(bundle.keys())


def test_ac_assemble_009_criterion_bundle_is_narrow(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build(repo_root)

    spec_linter = _load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    bundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)

    assert field(bundle, "component_id") == "comp-foo"
    assert field(bundle, "criterion_id") == "AC-FOO-001"
    assert field(bundle, "covers") == "R-FOO-001"

    criterion_text = field(bundle, "criterion_text")
    assert "Given x = 2" in criterion_text
    assert "Then it returns 4" in criterion_text

    requirement_text = field(bundle, "requirement_text")
    assert "`foo(x)` MUST return `2 * x`" in requirement_text

    interface = field(bundle, "interface")
    assert "foo(x: int) -> int" in interface

    glossary = field(bundle, "glossary")
    assert "a test term" in glossary

    names = _field_names(bundle)
    for forbidden in ("constraints", "hint_code", "spec"):
        assert forbidden not in names, forbidden

    everything = "".join(repr(field(bundle, name)) for name in names)
    assert GEN_MARKER not in everything
    assert CONSTRAINTS_MARKER not in everything
    assert OTHER_REQ_MARKER not in everything
    assert OTHER_CRIT_MARKER not in everything