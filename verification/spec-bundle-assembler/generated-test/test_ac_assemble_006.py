# hotdocs-criterion: sha256:09fffeba697070e942dfac9be8dffb08b47ddf93fd0089a2862172eb35cdbef0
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


def _lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


FIELD_NAMES = [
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
    "indirect_code",
    "testing_hash",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _as_ordered_items(bundle):
    if dataclasses.is_dataclass(bundle) and not isinstance(bundle, type):
        names = [f.name for f in dataclasses.fields(bundle)]
    else:
        names = list(FIELD_NAMES)
    return names, [(name, field(bundle, name)) for name in names]


def _serialize(bundle):
    names, items = _as_ordered_items(bundle)
    payload = [[name, value] for name, value in items]
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def test_assemble_twice_on_unchanged_corpus_gives_byte_identical_bundles(tmp_path):
    repo_root = tmp_path / "repo"
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]", purpose="Baz uses foo."))
    write_fixture(repo_root, files)
    _lint_clean(repo_root)

    first = spec_bundle_assembler.assemble("comp-baz", repo_root)
    second = spec_bundle_assembler.assemble("comp-baz", repo_root)

    names_first, items_first = _as_ordered_items(first)
    names_second, items_second = _as_ordered_items(second)
    assert names_first == names_second

    # Every field equal, including the hash and nested dict ordering.
    for (name_a, value_a), (name_b, value_b) in zip(items_first, items_second):
        assert name_a == name_b
        assert value_a == value_b, "field " + repr(name_a) + " differs between runs"
        if isinstance(value_a, dict):
            assert list(value_a.keys()) == list(value_b.keys()), (
                "key order of " + repr(name_a) + " differs between runs"
            )

    assert field(first, "spec_bundle_hash") == field(second, "spec_bundle_hash")
    assert _serialize(first) == _serialize(second)


def test_assemble_twice_on_unchanged_corpus_for_component_without_dependencies(tmp_path):
    repo_root = tmp_path / "repo"
    write_fixture(repo_root, component_files("foo"))
    _lint_clean(repo_root)

    first = spec_bundle_assembler.assemble("comp-foo", repo_root)
    second = spec_bundle_assembler.assemble("comp-foo", repo_root)

    assert _serialize(first) == _serialize(second)
    assert field(first, "spec_bundle_hash") == field(second, "spec_bundle_hash")