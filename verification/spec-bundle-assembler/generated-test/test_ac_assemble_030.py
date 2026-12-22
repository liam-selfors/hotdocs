# hotdocs-criterion: sha256:d082aa441a72f1cf1731ec77e248574e4178d9ca05fcc57d430106c4b093aefe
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


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def resolve_body_returning(up):
    return (
        "    return {'up': {'distribution': " + repr("upfoo")
        + ", 'version': " + repr("1.2")
        + ", 'root': Path(" + repr(str(up)) + ")}}\n"
    )


def write_stand_in(repo_root, resolve_body):
    source = (
        "from pathlib import Path\n"
        "\n"
        "\n"
        "class UpstreamError(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def check(repo_root):\n"
        "    return []\n"
        "\n"
        "\n"
        "def resolve(repo_root):\n"
        + resolve_body
    )
    path = repo_root / "gen" / "upstream-linker" / "upstream_linker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def build_fixture(tmp_path, depends_on='["up:comp-foo"]'):
    up = tmp_path / "up"
    write_fixture(up, component_files("foo"))
    component_md = up / "specs" / "components" / "foo" / "component.md"
    component_md.write_text(
        component_md.read_text(encoding="utf-8") + "\n## Scope\n\nOnly the fixture.\n",
        encoding="utf-8",
    )
    code = up / "gen" / "foo" / "foo.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_text('def foo(x):\n    """Double x."""\n    return 2 * x\n', encoding="utf-8")

    repo_root = tmp_path / "proj"
    write_fixture(repo_root, component_files("app", depends_on=depends_on))
    write_stand_in(repo_root, resolve_body_returning(up))
    return up, repo_root


def test_resolve_raising_gives_its_message(tmp_path):
    up, repo_root = build_fixture(tmp_path)
    message = "upstream up: upfoo is not installed in the python environment"
    write_stand_in(repo_root, "    raise UpstreamError(" + repr(message) + ")\n")
    assert_lint_clean(repo_root)

    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        spec_bundle_assembler.assemble("comp-app", repo_root)
    assert str(excinfo.value) == message


def test_resolve_without_the_name_gives_no_upstream_message(tmp_path):
    up, repo_root = build_fixture(tmp_path)
    write_stand_in(repo_root, "    return {}\n")
    assert_lint_clean(repo_root)

    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        spec_bundle_assembler.assemble("comp-app", repo_root)
    assert str(excinfo.value) == "up:comp-foo: hotdocs.toml declares no upstream up"


def test_missing_upstream_component_gives_no_component_message(tmp_path):
    up, repo_root = build_fixture(tmp_path, depends_on='["up:comp-gone"]')
    assert_lint_clean(repo_root)

    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        spec_bundle_assembler.assemble("comp-app", repo_root)
    assert str(excinfo.value) == "up:comp-gone: upstream up has no component comp-gone"