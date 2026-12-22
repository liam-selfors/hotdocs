# hotdocs-criterion: sha256:297d6109ff90eec94f36dbcea947b646ff4dca3b032434dc2f2e7ea145ec172e
import importlib.util
import inspect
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


BAR_SOURCE = (
    "def bar_get(key: str) -> str:\n"
    "    \"\"\"Return the stored value for key.\n"
    "\n"
    "    Further detail that is not the first line.\n"
    "    \"\"\"\n"
    "    return 'v'\n"
)


def test_dependency_usage_card_from_real_code_and_empty_for_none(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    files = {}
    files.update(component_files("foo", depends_on="[comp-bar, comp-baz]"))
    files.update(component_files("bar"))
    files.update(component_files("baz"))
    write_fixture(repo_root, files)

    # comp-bar's real code under its source_path
    bar_dir = repo_root / "legacy" / "bar"
    bar_dir.mkdir(parents=True, exist_ok=True)
    (bar_dir / "bar.py").write_text(BAR_SOURCE, encoding="utf-8")
    # comp-foo and comp-baz: source_path directories with no file in them
    (repo_root / "legacy" / "foo").mkdir(parents=True, exist_ok=True)
    (repo_root / "legacy" / "baz").mkdir(parents=True, exist_ok=True)

    lint_clean(repo_root)

    namespace = {}
    exec(compile(BAR_SOURCE, "bar.py", "exec"), namespace)
    bar_get = namespace["bar_get"]
    expected_signature = str(inspect.signature(bar_get))
    expected_doc_first = inspect.getdoc(bar_get).splitlines()[0]
    assert expected_signature == "(key: str) -> str"
    assert expected_doc_first == "Return the stored value for key."

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    usage = field(bundle, "dependency_usage")

    bar_card = usage["comp-bar"]
    assert isinstance(bar_card, str)
    assert "bar" in bar_card
    assert "legacy/bar/" in bar_card
    assert "bar_get" in bar_card
    assert expected_signature in bar_card
    assert expected_doc_first in bar_card

    assert "comp-baz" in usage
    assert usage["comp-baz"] == ""