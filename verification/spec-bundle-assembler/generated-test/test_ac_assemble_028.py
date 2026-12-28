# hotdocs-criterion: sha256:f431eb4ee857e62585d409ed633f88fa4c72e84e4d27ef2555eb196e711ff0d9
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


BAR_MARKER = "barmarkerfunction(x: int) -> Zebra"
APPLE_MARKER = "APPLE-SECTION-BODY-TEXT"
ZEBRA_MARKER = "ZEBRA-SECTION-BODY-TEXT"


def build(repo_root):
    files = {}
    files.update(component_files("foo", depends_on="[comp-bar]"))
    files.update(component_files("bar", purpose="Bar returns records."))
    files.update(component_files("baz", purpose="Baz owns record types."))
    files["specs/components/bar/interface/library.md"] = (
        "# Library\n"
        "\n"
        "```\n"
        + BAR_MARKER + "\n"
        "```\n"
        "\n"
        "Returns a Zebra record.\n"
        "\n"
        "Each Zebra lists one Apple.\n"
    )
    files["specs/components/baz/interface/data/Zebra.md"] = (
        "# `Zebra`\n"
        "\n"
        + ZEBRA_MARKER + "\n"
    )
    files["specs/components/baz/interface/data/Apple.md"] = (
        "# `Apple`\n"
        "\n"
        + APPLE_MARKER + "\n"
    )
    write_fixture(repo_root, files)


def check_entry(entry):
    assert isinstance(entry, str)
    assert BAR_MARKER in entry
    assert APPLE_MARKER in entry
    assert ZEBRA_MARKER in entry
    bar_at = entry.index(BAR_MARKER)
    apple_at = entry.index(APPLE_MARKER)
    zebra_at = entry.index(ZEBRA_MARKER)
    assert bar_at < apple_at < zebra_at
    # comp-bar's own content comes before any appended type's heading
    head = entry[:apple_at]
    assert "Each Zebra lists one Apple." in head
    apple_heading_region = entry[entry.index("Each Zebra lists one Apple.") + len("Each Zebra lists one Apple."):apple_at]
    assert "Apple" in apple_heading_region
    assert "comp-baz" in apple_heading_region
    zebra_heading_region = entry[apple_at + len(APPLE_MARKER):zebra_at]
    assert "Zebra" in zebra_heading_region
    assert "comp-baz" in zebra_heading_region


def test_ac_assemble_028(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build(repo_root)
    lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-foo", repo_root)
    deps = field(bundle, "dependency_interfaces")
    assert "comp-bar" in deps
    check_entry(deps["comp-bar"])

    cbundle = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    cdeps = field(cbundle, "dependency_interfaces")
    assert "comp-bar" in cdeps
    check_entry(cdeps["comp-bar"])