# hotdocs-criterion: sha256:3824c22908389970f07187829b6d46bca1f2e027f002b3f45219abcfc1913c32
import importlib.util
import re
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


HASH_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


def test_ac_assemble_033(tmp_path):
    repo_root = tmp_path
    files = {}
    files.update(component_files("foo", depends_on="[]"))
    files.update(component_files("bar", depends_on="[comp-foo]"))
    files.update(component_files("baz", depends_on="[comp-bar]"))
    files.update(component_files("qux", depends_on="[comp-baz]"))
    write_fixture(repo_root, files)
    for slug in ("foo", "bar", "baz", "qux"):
        code = repo_root / "legacy" / slug / (slug + ".py")
        code.parent.mkdir(parents=True, exist_ok=True)
        code.write_text("X = 1\n", encoding="utf-8")

    _lint_clean(repo_root)

    b = spec_bundle_assembler.assemble("comp-qux", repo_root)
    indirect = dict(field(b, "indirect_code"))
    assert sorted(indirect) == ["bar", "foo"]
    for value in indirect.values():
        assert isinstance(value, str)
        assert HASH_RE.match(value), value

    (repo_root / "legacy" / "foo" / "foo.py").write_text("X = 2\n", encoding="utf-8")
    b2 = spec_bundle_assembler.assemble("comp-qux", repo_root)
    indirect2 = dict(field(b2, "indirect_code"))
    assert indirect2["foo"] != indirect["foo"]
    assert indirect2["bar"] == indirect["bar"]
    assert field(b2, "spec_bundle_hash") == field(b, "spec_bundle_hash")
    assert dict(field(b2, "spec_bundle_parts")) == dict(field(b, "spec_bundle_parts"))

    (repo_root / "legacy" / "foo" / ".provenance.json").write_text("{}", encoding="utf-8")
    b3 = spec_bundle_assembler.assemble("comp-qux", repo_root)
    assert dict(field(b3, "indirect_code")) == indirect2

    b_baz = spec_bundle_assembler.assemble("comp-baz", repo_root)
    assert sorted(dict(field(b_baz, "indirect_code"))) == ["foo"]

    b_bar = spec_bundle_assembler.assemble("comp-bar", repo_root)
    assert dict(field(b_bar, "indirect_code")) == {}