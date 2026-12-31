# hotdocs-criterion: sha256:8b104932bd8eb447bcca9afc8de3fcd8f4f7096a1299ee745e0d66dd557e8ce9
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


def all_field_values(bundle):
    if dataclasses.is_dataclass(bundle):
        return {f.name: getattr(bundle, f.name) for f in dataclasses.fields(bundle)}
    return dict(bundle)


def flatten_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return "\n".join(str(k) + "\n" + flatten_text(v) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return "\n".join(flatten_text(v) for v in value)
    return str(value)


GEN_MARKER = "GENMARKERZQX"
OTHER_REQ_MARKER = "OTHERREQMARKERPLK"
CONSTRAINT_MARKER = "CONSTRAINTMARKERQWV"
COVERED_REQ_MARKER = "COVEREDREQMARKERJHN"
TARGET_AC_MARKER = "TARGETACMARKERBVC"
OTHER_AC_MARKER = "OTHERACMARKERTRE"


def build_repo(repo_root):
    files = component_files("foo")
    base = "specs/components/foo/"
    files[base + "requirements/R-FOO-001.md"] = (
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — `foo(x)` MUST return `2 * x`, " + OTHER_REQ_MARKER + ".\n"
    )
    files[base + "acceptance/AC-FOO-001.md"] = (
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = 2 and " + OTHER_AC_MARKER + "\n"
        "When foo(x) is called\n"
        "Then it returns 4\n"
        "```\n"
    )
    files[base + "requirements/R-FOO-002.md"] = (
        "# R-FOO-002\n"
        "\n"
        "**R-FOO-002** — `foo(x)` MUST return `0` for `x = 0`, " + COVERED_REQ_MARKER + ".\n"
    )
    files[base + "acceptance/AC-FOO-002.md"] = (
        "# AC-FOO-002\n"
        "\n"
        "Covers: R-FOO-002\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = 0 and " + TARGET_AC_MARKER + "\n"
        "When foo(x) is called\n"
        "Then it returns 0\n"
        "```\n"
    )
    files[base + "constraints.md"] = (
        "# Constraints\n\nThe code avoids " + CONSTRAINT_MARKER + ".\n"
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
    (gen_dir / "NOTES.md").write_text(GEN_MARKER + " notes\n", encoding="utf-8")


def lint_fixture(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_criterion_bundle_contains_only_its_own_inputs(tmp_path):
    repo_root = tmp_path
    build_repo(repo_root)
    lint_fixture(repo_root)

    bundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-002", repo_root)

    assert field(bundle, "component_id") == "comp-foo"
    assert field(bundle, "criterion_id") == "AC-FOO-002"
    assert field(bundle, "covers") == "R-FOO-002"

    criterion_text = field(bundle, "criterion_text")
    assert TARGET_AC_MARKER in criterion_text
    assert "Then it returns 0" in criterion_text
    assert OTHER_AC_MARKER not in criterion_text

    requirement_text = field(bundle, "requirement_text")
    assert COVERED_REQ_MARKER in requirement_text
    assert "R-FOO-002" in requirement_text

    interface = field(bundle, "interface")
    assert "foo(x: int) -> int" in interface

    glossary = field(bundle, "glossary")
    assert "a test term" in glossary

    values = all_field_values(bundle)
    for name, value in values.items():
        text = flatten_text(value)
        assert GEN_MARKER not in text, "field " + repr(name) + " carries gen/foo/ content"
        assert OTHER_REQ_MARKER not in text, "field " + repr(name) + " carries another requirement's text"
        assert CONSTRAINT_MARKER not in text, "field " + repr(name) + " carries constraints.md"
        assert "def foo(x):" not in text, "field " + repr(name) + " carries gen/foo/ code"

    forbidden_names = {"hint_code", "constraints", "spec", "gen", "code"}
    assert not (forbidden_names & set(values.keys()))