# hotdocs-criterion: sha256:fa1289947f73de19a834bdd87fd0e0c808c9a5ac13909c8bcde7385e382b2855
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


BAR_LIBRARY = (
    "# Library\n"
    "\n"
    "BARLIBRARYTEXT\n"
    "\n"
    "```\n"
    "bar_zebra() -> Zebra\n"
    "```\n"
    "\n"
    "It also returns an Apple from bar_apple.\n"
)

ZEBRA_DATA = "# `Zebra`\n\nZEBRABODYTEXT\n"
APPLE_DATA = "# `Apple`\n\nAPPLEBODYTEXT\n"


def build(repo_root):
    files = {}
    files.update(component_files("foo", depends_on="[comp-bar]"))
    bar = component_files("bar")
    bar["specs/components/bar/interface/library.md"] = BAR_LIBRARY
    files.update(bar)
    baz = component_files("baz")
    baz["specs/components/baz/interface/data/Zebra.md"] = ZEBRA_DATA
    baz["specs/components/baz/interface/data/Apple.md"] = APPLE_DATA
    files.update(baz)
    write_fixture(repo_root, files)


def check_entry(entry):
    assert isinstance(entry, str)
    bar_idx = entry.find("BARLIBRARYTEXT")
    apple_idx = entry.find("APPLEBODYTEXT")
    zebra_idx = entry.find("ZEBRABODYTEXT")
    assert bar_idx != -1, entry
    assert apple_idx != -1, entry
    assert zebra_idx != -1, entry
    # comp-bar's own content first
    assert entry.lstrip().startswith(BAR_LIBRARY.strip()), entry
    assert bar_idx < apple_idx < zebra_idx, entry
    # Apple's section precedes Zebra's section, both after bar's content
    own_end = entry.find(BAR_LIBRARY.strip()) + len(BAR_LIBRARY.strip())
    appended = entry[own_end:]
    assert appended.find("APPLEBODYTEXT") < appended.find("ZEBRABODYTEXT"), entry
    # labeled with the real owner
    assert "comp-baz" in appended, entry


def test_ac_assemble_028(tmp_path):
    repo_root = tmp_path / "repo"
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