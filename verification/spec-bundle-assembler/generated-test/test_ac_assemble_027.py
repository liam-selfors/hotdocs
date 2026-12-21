# hotdocs-criterion: sha256:a53b3c619daa0305e19d6ca08692d8292e5e67aeba07732b844d61870243e5aa
"""AC-ASSEMBLE-027: a target's own acceptance criteria are hashed into
spec_bundle_hash and spec_bundle_parts["spec"], never into
dependency_code or any bundle text; a dependency's criteria are not hashed."""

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


def _assert_lint_clean(repo_root):
    spec_linter = _load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def _build(repo_root):
    repo_root.mkdir(parents=True, exist_ok=True)
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    _assert_lint_clean(repo_root)
    return repo_root


FOO_ACCEPTANCE = Path("specs/components/foo/acceptance")


def _append_line(repo_root):
    target = repo_root / FOO_ACCEPTANCE / "AC-FOO-001.md"
    text = target.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    target.write_text(text + "And nothing else.\n", encoding="utf-8")


def _add_copy(repo_root):
    src = repo_root / FOO_ACCEPTANCE / "AC-FOO-001.md"
    dst = repo_root / FOO_ACCEPTANCE / "AC-FOO-099.md"
    text = src.read_text(encoding="utf-8").replace("AC-FOO-001", "AC-FOO-099")
    dst.write_text(text, encoding="utf-8")


def _parts(bundle):
    parts = field(bundle, "spec_bundle_parts")
    return parts


def _check_target_edit(repo_root, edit):
    before = spec_bundle_assembler.assemble("comp-foo", repo_root)
    edit(repo_root)
    _assert_lint_clean(repo_root)
    after = spec_bundle_assembler.assemble("comp-foo", repo_root)

    before_hash = field(before, "spec_bundle_hash")
    after_hash = field(after, "spec_bundle_hash")
    assert isinstance(before_hash, str) and before_hash.startswith("sha256:")
    assert isinstance(after_hash, str) and after_hash.startswith("sha256:")
    assert before_hash != after_hash

    before_parts = _parts(before)
    after_parts = _parts(after)
    assert before_parts["spec"] != after_parts["spec"]
    assert before_parts["dependency_code"] == after_parts["dependency_code"]

    for name in ("spec", "interface", "constraints"):
        assert field(before, name) == field(after, name), name


def test_appending_a_line_to_a_criterion_changes_spec_hash_only(tmp_path):
    repo_root = _build(tmp_path / "append")
    _check_target_edit(repo_root, _append_line)


def test_adding_a_criterion_changes_spec_hash_only(tmp_path):
    repo_root = _build(tmp_path / "add")
    _check_target_edit(repo_root, _add_copy)


def test_a_dependencys_criteria_are_not_hashed(tmp_path):
    repo_root = _build(tmp_path / "dependent")
    before = spec_bundle_assembler.assemble("comp-baz", repo_root)
    _append_line(repo_root)
    _assert_lint_clean(repo_root)
    after = spec_bundle_assembler.assemble("comp-baz", repo_root)
    assert field(before, "spec_bundle_hash") == field(after, "spec_bundle_hash")