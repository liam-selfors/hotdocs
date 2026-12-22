# hotdocs-criterion: sha256:8a142bebbb179c75a47d8cc9f86430f3d08f3025bbbfd1784f794f2373a7bc6f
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


GEN_MARKER = "GENCODEMARKERQX7"
OTHER_REQ_MARKER = "OTHERREQMARKERQX7"
CONSTRAINTS_MARKER = "CONSTRAINTSMARKERQX7"


def _lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def _all_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _all_strings(k)
            yield from _all_strings(v)
    elif isinstance(value, (list, tuple, set)):
        for v in value:
            yield from _all_strings(v)


def _field_names(bundle):
    if dataclasses.is_dataclass(bundle):
        return [f.name for f in dataclasses.fields(bundle)]
    return list(bundle.keys())


def test_ac_assemble_009(tmp_path):
    repo_root = tmp_path / "repo"
    files = component_files("foo")
    files["specs/components/foo/constraints.md"] = (
        "# Constraints\n\n" + CONSTRAINTS_MARKER + " no global state.\n"
    )
    files["specs/components/foo/requirements/R-FOO-002.md"] = (
        "# R-FOO-002\n"
        "\n"
        "**R-FOO-002** — `foo(x)` MUST log " + OTHER_REQ_MARKER + " on every call.\n"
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
        "Then a log line is written\n"
        "```\n"
    )
    write_fixture(repo_root, files)
    gen_file = repo_root / "gen" / "foo" / "foo.py"
    gen_file.parent.mkdir(parents=True, exist_ok=True)
    gen_file.write_text(
        "# " + GEN_MARKER + "\n"
        "def foo(x):\n"
        "    return 2 * x\n",
        encoding="utf-8",
    )

    _lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)

    criterion_text = field(bundle, "criterion_text")
    requirement_text = field(bundle, "requirement_text")
    interface = field(bundle, "interface")
    glossary = field(bundle, "glossary")

    # That criterion's text.
    assert "Given x = 2" in criterion_text
    assert "Then it returns 4" in criterion_text
    assert field(bundle, "covers") == "R-FOO-001"
    # Its covered requirement's text.
    assert "`foo(x)` MUST return `2 * x`" in requirement_text
    # The interface.
    assert "foo(x: int) -> int" in interface
    # The glossary.
    assert "a test term" in glossary

    # No field derived from gen/<component>/, other requirements, or constraints.md.
    names = _field_names(bundle)
    for forbidden in ("constraints", "hint_code", "spec"):
        assert forbidden not in names

    if dataclasses.is_dataclass(bundle):
        values = [getattr(bundle, n) for n in names]
    else:
        values = [bundle[n] for n in names]
    texts = list(_all_strings(values))
    for marker in (GEN_MARKER, OTHER_REQ_MARKER, CONSTRAINTS_MARKER):
        for text in texts:
            assert marker not in text, marker