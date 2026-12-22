# hotdocs-criterion: sha256:4c4535a9165204ae93f85666e2a4d7768bce9faefb7a53e85495d33f161ecd97
import importlib.util
import sys
from pathlib import Path

import spec_bundle_assembler


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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


def load_spec_linter():
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def build_upstream_fixture(tmp_path):
    up = tmp_path / "up"
    write_fixture(up, component_files("foo"))
    comp_md = up / "specs" / "components" / "foo" / "component.md"
    with comp_md.open("a", encoding="utf-8") as fh:
        fh.write("\n## Scope\n\nOnly the fixture.\n")
    foo_py = up / "gen" / "foo" / "foo.py"
    foo_py.parent.mkdir(parents=True, exist_ok=True)
    foo_py.write_text('def foo(x):\n    """Double x."""\n    return 2 * x\n', encoding="utf-8")

    repo_root = tmp_path / "proj"
    write_fixture(repo_root, component_files("app", depends_on='["up:comp-foo"]'))

    stand_in = repo_root / "gen" / "upstream-linker" / "upstream_linker.py"
    stand_in.parent.mkdir(parents=True, exist_ok=True)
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
        "    return {" + repr("up") + ": {"
        + repr("distribution") + ": " + repr("upfoo") + ", "
        + repr("version") + ": " + repr("1.2") + ", "
        + repr("root") + ": Path(" + repr(str(up)) + ")}}\n"
    )
    stand_in.write_text(source, encoding="utf-8")
    return up, repo_root


def test_ac_assemble_031_upstream_dependency_read_from_upstream_root(tmp_path):
    up, repo_root = build_upstream_fixture(tmp_path)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    b = spec_bundle_assembler.assemble("comp-app", repo_root)

    interfaces = field(b, "dependency_interfaces")
    assert list(interfaces) == ["up:comp-foo"]
    assert "foo(x: int) -> int" in interfaces["up:comp-foo"]

    assert dict(field(b, "dependency_context")) == {"up:comp-foo": "Foo doubles a number."}

    usage = field(b, "dependency_usage")["up:comp-foo"]
    assert "up__foo" in usage
    assert "gen/up--foo/" in usage
    assert "foo(x)" in usage
    assert "Double x." in usage

    cb = spec_bundle_assembler.assemble_criterion("comp-app", "AC-APP-001", repo_root)
    cb_interfaces = field(cb, "dependency_interfaces")
    assert "foo(x: int) -> int" in cb_interfaces["up:comp-foo"]


def test_ac_assemble_031_unimportable_upstream_module_gives_empty_card(tmp_path):
    up, repo_root = build_upstream_fixture(tmp_path)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    (up / "gen" / "foo" / "foo.py").write_text("import nope_not_a_module\n", encoding="utf-8")

    b = spec_bundle_assembler.assemble("comp-app", repo_root)

    usage = field(b, "dependency_usage")["up:comp-foo"]
    assert "up__foo" in usage
    assert "gen/up--foo/" in usage
    assert "foo(x)" not in usage