# hotdocs-criterion: sha256:5b38823a8ab67c361aa0a90fa78ffa7e1ff0d878e93a575e43a052b5ee762756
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


COMPONENT_MD = "specs/components/foo/component.md"


def build_broken_corpus(repo_root):
    spec_linter = load_spec_linter()

    # A clean corpus first: the fixture itself is lint-clean.
    write_fixture(repo_root, component_files("foo"))
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    # Now break foo's own component.md: depends_on names a component that
    # does not exist, a hard-fail finding whose file is that component.md.
    broken = component_files("foo", depends_on="[comp-nonexistent]")
    (repo_root / COMPONENT_MD).write_text(broken[COMPONENT_MD], encoding="utf-8")

    report = spec_linter.lint(None, repo_root)
    assert report.hard_failures >= 1
    in_component_md = [
        f for f in field(report, "findings")
        if field(f, "severity") == "fail"
        and str(field(f, "file") or "").replace("\\", "/").endswith(COMPONENT_MD)
    ]
    assert in_component_md, "fixture must yield a hard-fail finding in foo's component.md"
    return report


def test_assemble_refuses_corpus_with_hard_fail_in_target_component_md(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_broken_corpus(repo_root)

    result = None
    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        result = spec_bundle_assembler.assemble("comp-foo", repo_root)
    assert result is None
    assert str(excinfo.value).startswith("corpus is not lint-clean: ")


def test_assemble_criterion_refuses_corpus_with_hard_fail_in_target_component_md(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_broken_corpus(repo_root)

    result = None
    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        result = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert result is None
    assert str(excinfo.value).startswith("corpus is not lint-clean: ")