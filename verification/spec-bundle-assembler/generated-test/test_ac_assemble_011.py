# hotdocs-criterion: sha256:ba751351db482341e0bdb0aa5ab843986cabb4a69d57678fd439e91c5dd562bb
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


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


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
    "    " + repr("Return the value stored under key.\n\n    Longer explanation that is not the first line.\n    ") + "\n"
    "    return 'value-' + key\n"
)


def test_ac_assemble_011_dependency_usage_card(tmp_path):
    repo_root = tmp_path / "repo"
    files = {}
    files.update(component_files("foo", depends_on="[comp-bar, comp-baz]"))
    files.update(component_files("bar", purpose="Bar stores values."))
    files.update(component_files("baz", purpose="Baz has no code yet."))
    write_fixture(repo_root, files)

    bar_file = repo_root / "legacy" / "bar" / "bar.py"
    bar_file.parent.mkdir(parents=True, exist_ok=True)
    bar_file.write_text(BAR_SOURCE, encoding="utf-8")

    assert not (repo_root / "legacy" / "baz").exists() or not any((repo_root / "legacy" / "baz").iterdir())

    # Expected facts from the dependency's own real code, loaded under a
    # name that does not collide with anything the assembler may load.
    probe = load_module(bar_file, "ac_assemble_011_bar_probe")
    try:
        expected_signature = str(inspect.signature(probe.bar_get))
        expected_doc_first_line = inspect.getdoc(probe.bar_get).splitlines()[0]
    finally:
        sys.modules.pop("ac_assemble_011_bar_probe", None)

    assert expected_doc_first_line == "Return the value stored under key."

    lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    usage = field(bundle, "dependency_usage")

    assert "comp-bar" in usage
    bar_card = usage["comp-bar"]
    assert isinstance(bar_card, str)
    assert "bar" in bar_card
    assert "legacy/bar/" in bar_card
    assert "bar_get" in bar_card
    assert expected_signature in bar_card
    assert expected_doc_first_line in bar_card
    # never source text
    assert "return 'value-' + key" not in bar_card
    assert "Longer explanation that is not the first line." not in bar_card

    assert "comp-baz" in usage
    assert usage["comp-baz"] == ""