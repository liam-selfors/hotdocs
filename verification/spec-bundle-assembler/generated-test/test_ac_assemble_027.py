# hotdocs-criterion: sha256:a1a8fbb9a2830731436b672fc97633c67bf4d4cc0c3df5876f10cd1259abc04b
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


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def build(repo_root):
    files = dict(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    assert_lint_clean(repo_root)


ACCEPTANCE = Path("specs") / "components" / "foo" / "acceptance"


def append_line(repo_root):
    path = repo_root / ACCEPTANCE / "AC-FOO-001.md"
    text = path.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    path.write_text(text + "And nothing else.\n", encoding="utf-8")


def add_copy(repo_root):
    src = repo_root / ACCEPTANCE / "AC-FOO-001.md"
    text = src.read_text(encoding="utf-8").replace("AC-FOO-001", "AC-FOO-099")
    (repo_root / ACCEPTANCE / "AC-FOO-099.md").write_text(text, encoding="utf-8")


def snapshot(bundle):
    parts = field(bundle, "spec_bundle_parts")
    return {
        "hash": field(bundle, "spec_bundle_hash"),
        "parts_spec": field(parts, "spec"),
        "parts_dep": field(parts, "dependency_code"),
        "spec": field(bundle, "spec"),
        "interface": field(bundle, "interface"),
        "constraints": field(bundle, "constraints"),
    }


@pytest.mark.parametrize("edit", [append_line, add_copy], ids=["append-line", "new-criterion"])
def test_criterion_edit_changes_spec_hash_only(tmp_path, edit):
    repo_root = tmp_path / "repo"
    build(repo_root)

    before = snapshot(spec_bundle_assembler.assemble("comp-foo", repo_root))
    edit(repo_root)
    after = snapshot(spec_bundle_assembler.assemble("comp-foo", repo_root))

    assert before["hash"].startswith("sha256:")
    assert after["hash"] != before["hash"]
    assert after["parts_spec"] != before["parts_spec"]
    assert after["parts_dep"] == before["parts_dep"]
    assert after["spec"] == before["spec"]
    assert after["interface"] == before["interface"]
    assert after["constraints"] == before["constraints"]


def test_dependency_criteria_not_hashed(tmp_path):
    repo_root = tmp_path / "repo"
    build(repo_root)

    before = field(spec_bundle_assembler.assemble("comp-baz", repo_root), "spec_bundle_hash")
    append_line(repo_root)
    after = field(spec_bundle_assembler.assemble("comp-baz", repo_root), "spec_bundle_hash")

    assert before.startswith("sha256:")
    assert after == before