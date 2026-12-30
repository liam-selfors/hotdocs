# hotdocs-criterion: sha256:4a4cb907ea5e9629c27a4d51d7caa973d9bbd98dfa576cd78525c5b2ea69c55a
import collections.abc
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


def test_dependency_interfaces_holds_dependency_interface_only(tmp_path):
    repo_root = tmp_path
    foo_files = component_files("foo")
    files = dict(foo_files)
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble_criterion("comp-baz", "AC-BAZ-001", repo_root)
    deps = field(bundle, "dependency_interfaces")

    assert deps is not None
    assert isinstance(deps, collections.abc.Mapping)
    assert "comp-foo" in deps
    value = deps["comp-foo"]
    assert isinstance(value, str)

    interface_paths = [p for p in foo_files if p.startswith("specs/components/foo/interface/")]
    assert interface_paths
    interface_lines = set()
    for p in interface_paths:
        text = foo_files[p]
        assert text.strip() in value
        interface_lines.update(line.strip() for line in text.splitlines())

    other_paths = [
        p for p in foo_files
        if p == "specs/components/foo/component.md"
        or p.startswith("specs/components/foo/requirements/")
        or p == "specs/components/foo/constraints.md"
    ]
    assert len(other_paths) == 3
    value_lines = set(line.strip() for line in value.splitlines())
    for p in other_paths:
        for line in foo_files[p].splitlines():
            stripped = line.strip()
            if not stripped or stripped in interface_lines:
                continue
            assert stripped not in value_lines, (p, stripped)


def test_no_depends_on_gives_empty_mapping(tmp_path):
    repo_root = tmp_path
    write_fixture(repo_root, component_files("foo"))
    lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    deps = field(bundle, "dependency_interfaces")

    assert deps is not None
    assert isinstance(deps, collections.abc.Mapping)
    assert len(deps) == 0
    assert dict(deps) == {}