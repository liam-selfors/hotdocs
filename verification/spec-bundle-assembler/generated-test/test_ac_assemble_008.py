# hotdocs-criterion: sha256:a0030e33556e3c9d97a597508b1a960c9b5fb0f7e23832cd5d8238019f375e30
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


def lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


OTHER_FIELDS = [
    "component_id",
    "spec",
    "interface",
    "constraints",
    "dependency_interfaces",
    "dependency_context",
    "dependency_usage",
    "vars",
    "glossary",
    "indirect_code",
    "testing_hash",
]


def test_hint_mode_adds_gen_content_as_hint_code(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    write_fixture(repo_root, component_files("foo"))

    gen_dir = repo_root / "gen" / "foo"
    gen_dir.mkdir(parents=True, exist_ok=True)
    code_text = 'def foo(x):\n    """Double x."""\n    return 2 * x\n'
    helper_text = "HELPER = 'hint-marker-7f3a'\n"
    (gen_dir / "foo.py").write_text(code_text, encoding="utf-8")
    (gen_dir / "helper.py").write_text(helper_text, encoding="utf-8")

    lint_clean(repo_root)

    cold = spec_bundle_assembler.assemble("comp-foo", repo_root, mode="cold")
    hint = spec_bundle_assembler.assemble("comp-foo", repo_root, mode="hint")

    # hint_code holds gen/foo/ content keyed by relative path
    assert field(cold, "hint_code") is None
    hint_code = field(hint, "hint_code")
    assert isinstance(hint_code, dict)
    assert hint_code.get("foo.py") == code_text
    assert hint_code.get("helper.py") == helper_text

    # Every other field except the hash and parts matches cold mode
    for name in OTHER_FIELDS:
        assert field(hint, name) == field(cold, name), name

    # The hint content is never merged into the cold fields
    for name in ("spec", "interface", "constraints", "glossary"):
        assert "hint-marker-7f3a" not in field(hint, name), name

    # spec_bundle_hash and spec_bundle_parts' spec differ from cold mode's
    assert field(hint, "spec_bundle_hash") != field(cold, "spec_bundle_hash")
    hint_parts = field(hint, "spec_bundle_parts")
    cold_parts = field(cold, "spec_bundle_parts")
    assert hint_parts["spec"] != cold_parts["spec"]