# hotdocs-criterion: sha256:738f8320d9e9fb707e355e538af9b94afee42acfe2b1fcd5ca1519a22bfa6fab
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


def lint_fixture(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


BAR_ZEBRA_LINE = "bar_zebra() -> Zebra"
BAR_APPLE_LINE = "bar_apple() -> Apple"
APPLE_TEXT = "An apple record, fixture sentence one."
ZEBRA_TEXT = "A zebra record, fixture sentence two."


def build(repo_root):
    files = {}
    files.update(component_files("foo", depends_on="[comp-bar]"))
    files.update(component_files("bar"))
    files.update(component_files("baz"))
    files["specs/components/bar/interface/library.md"] = (
        "# Library\n"
        "\n"
        "```\n"
        + BAR_ZEBRA_LINE + "\n"
        + BAR_APPLE_LINE + "\n"
        "```\n"
    )
    files["specs/components/baz/interface/data/Zebra.md"] = (
        "# Zebra\n"
        "\n"
        + ZEBRA_TEXT + "\n"
    )
    files["specs/components/baz/interface/data/Apple.md"] = (
        "# Apple\n"
        "\n"
        + APPLE_TEXT + "\n"
    )
    write_fixture(repo_root, files)


def check_order(entry):
    assert isinstance(entry, str)
    own_zebra = entry.find(BAR_ZEBRA_LINE)
    own_apple = entry.find(BAR_APPLE_LINE)
    apple = entry.find(APPLE_TEXT)
    zebra = entry.find(ZEBRA_TEXT)
    assert own_zebra != -1, entry
    assert own_apple != -1, entry
    assert apple != -1, entry
    assert zebra != -1, entry
    own_end = max(own_zebra, own_apple)
    assert own_end < apple, entry
    assert apple < zebra, entry


def test_ac_assemble_028(tmp_path):
    repo_root = tmp_path
    build(repo_root)
    lint_fixture(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    deps = field(bundle, "dependency_interfaces")
    assert "comp-bar" in deps
    check_order(deps["comp-bar"])

    cbundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    cdeps = field(cbundle, "dependency_interfaces")
    assert "comp-bar" in cdeps
    check_order(cdeps["comp-bar"])