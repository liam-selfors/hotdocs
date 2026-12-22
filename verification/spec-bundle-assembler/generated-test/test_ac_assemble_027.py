# hotdocs-criterion: sha256:2bee52f4deacadfde4ea3eff2208943f81f35350bd7b35d63eaf93d55e83a04c
"""AC-ASSEMBLE-027: a component's own acceptance criteria are hashed
(spec part only); a dependency's criteria are not hashed (R-ASSEMBLE-007)."""

import importlib.util
import sys
from pathlib import Path

import pytest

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


def load_spec_linter():
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def build_fixture(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0
    return repo_root


def acceptance_dir(repo_root):
    return repo_root / "specs" / "components" / "foo" / "acceptance"


def edit_append_line(repo_root):
    path = acceptance_dir(repo_root) / "AC-FOO-001.md"
    text = path.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text + "And nothing else.\n", encoding="utf-8")


def edit_add_criterion(repo_root):
    src = acceptance_dir(repo_root) / "AC-FOO-001.md"
    text = src.read_text(encoding="utf-8")
    dst = acceptance_dir(repo_root) / "AC-FOO-099.md"
    dst.write_text(text.replace("AC-FOO-001", "AC-FOO-099"), encoding="utf-8")


def snapshot(bundle):
    parts = field(bundle, "spec_bundle_parts")
    return {
        "hash": field(bundle, "spec_bundle_hash"),
        "parts_spec": parts["spec"],
        "parts_dependency_code": parts["dependency_code"],
        "spec": field(bundle, "spec"),
        "interface": field(bundle, "interface"),
        "constraints": field(bundle, "constraints"),
    }


@pytest.mark.parametrize("edit", [edit_append_line, edit_add_criterion],
                         ids=["append-line", "add-criterion"])
def test_own_acceptance_edit_changes_spec_hash_only(tmp_path, edit):
    repo_root = build_fixture(tmp_path / "repo")

    before = snapshot(spec_bundle_assembler.assemble("comp-foo", repo_root))
    edit(repo_root)
    after = snapshot(spec_bundle_assembler.assemble("comp-foo", repo_root))

    assert before["hash"].startswith("sha256:")
    assert after["hash"] != before["hash"]
    assert after["parts_spec"] != before["parts_spec"]
    assert after["parts_dependency_code"] == before["parts_dependency_code"]
    assert after["spec"] == before["spec"]
    assert after["interface"] == before["interface"]
    assert after["constraints"] == before["constraints"]


def test_dependency_acceptance_edit_does_not_change_dependent_hash(tmp_path):
    repo_root = build_fixture(tmp_path / "repo")

    before = spec_bundle_assembler.assemble("comp-baz", repo_root)
    before_hash = field(before, "spec_bundle_hash")
    edit_append_line(repo_root)
    after = spec_bundle_assembler.assemble("comp-baz", repo_root)

    assert before_hash.startswith("sha256:")
    assert field(after, "spec_bundle_hash") == before_hash