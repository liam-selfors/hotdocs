# hotdocs-criterion: sha256:298f4aea1007178fa4113df067a5d707231e59fc59408b5914de9796d433a8a5
"""AC-ASSEMBLE-010: dependency_context carries a dependency's Purpose only.

Given a component that depends_on comp-bar, whose Purpose section reads
"Caches results." and whose Rationale section cites D13, when assemble
runs for the dependent component, dependency_context["comp-bar"] is
exactly "Caches results." with no mention of D13 or any other Rationale
content anywhere in the assembled bundle.
"""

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


BUNDLE_FIELDS = [
    "component_id",
    "spec_bundle_hash",
    "spec",
    "interface",
    "constraints",
    "dependency_interfaces",
    "dependency_context",
    "dependency_usage",
    "vars",
    "glossary",
    "hint_code",
    "spec_bundle_parts",
]

RATIONALE_TEXT = "Chosen to avoid recomputing expensive lookups"


def lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    report = spec_linter.lint(None, repo_root)
    assert report.hard_failures == 0, report.to_json()


def build_corpus(repo_root):
    bar_purpose = (
        "Caches results.\n"
        "\n"
        "## Rationale\n"
        "\n"
        + RATIONALE_TEXT + " (`D13`).\n"
    )
    files = {}
    files.update(component_files("bar", purpose=bar_purpose))
    files.update(component_files("foo", depends_on="[comp-bar]"))
    files["specs/decisions/D13.md"] = (
        "---\n"
        "id: D13\n"
        "title: Cache results\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "---\n"
        "\n"
        "# D13\n"
        "\n"
        "Cache results to avoid recomputation.\n"
    )
    write_fixture(repo_root, files)


def test_ac_assemble_010_dependency_context_is_purpose_only(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)

    dependency_context = field(bundle, "dependency_context")
    assert "comp-bar" in dependency_context
    assert dependency_context["comp-bar"] == "Caches results."

    for name in BUNDLE_FIELDS:
        value = field(bundle, name)
        text = json.dumps(value, default=str, ensure_ascii=False) if not isinstance(value, str) else value
        assert "D13" not in text, (name, text)
        assert RATIONALE_TEXT not in text, (name, text)
        assert "Rationale" not in text, (name, text)