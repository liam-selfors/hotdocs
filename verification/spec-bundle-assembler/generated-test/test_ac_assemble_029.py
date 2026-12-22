# hotdocs-criterion: sha256:38cf1236f1df97c2f2c5f695128bfea157ccb6f77250941eadbf93760e20e891
import importlib.util
import shutil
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


def write_stand_in(repo_root, up_root):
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
        + repr("root") + ": Path(" + repr(str(up_root)) + ")}}\n"
    )
    path = repo_root / "gen" / "upstream-linker" / "upstream_linker.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")


def build_upstream_fixture(tmp_path):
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
    write_fixture(repo_root, component_files("app", depends_on='["up:comp-foo"]'))
    write_stand_in(repo_root, up)
    return up, repo_root


def lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def snapshot(repo_root):
    bundle = spec_bundle_assembler.assemble("comp-app", repo_root)
    bundle_hash = field(bundle, "spec_bundle_hash")
    parts = field(bundle, "spec_bundle_parts")
    assert isinstance(bundle_hash, str) and bundle_hash.startswith("sha256:")
    return bundle_hash, parts["spec"], parts["dependency_code"]


def replace_in(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def test_upstream_interface_change_changes_spec_part_only(tmp_path):
    up, repo_root = build_upstream_fixture(tmp_path)
    lint_clean(repo_root)
    h1, spec1, code1 = snapshot(repo_root)

    replace_in(up / "specs" / "components" / "foo" / "interface" / "library.md",
               "foo(x: int)", "foo(y: int)")
    h2, spec2, code2 = snapshot(repo_root)

    assert h2 != h1
    assert spec2 != spec1
    assert code2 == code1


def test_upstream_code_change_changes_dependency_code_part_only(tmp_path):
    up, repo_root = build_upstream_fixture(tmp_path)
    lint_clean(repo_root)
    h1, spec1, code1 = snapshot(repo_root)

    replace_in(up / "gen" / "foo" / "foo.py", "2 * x", "x + x")
    h2, spec2, code2 = snapshot(repo_root)

    assert h2 != h1
    assert code2 != code1
    assert spec2 == spec1


def test_upstream_requirement_change_leaves_hash(tmp_path):
    up, repo_root = build_upstream_fixture(tmp_path)
    lint_clean(repo_root)
    h1, _, _ = snapshot(repo_root)

    replace_in(up / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md",
               "2 * x", "3 * x")
    h2, _, _ = snapshot(repo_root)

    assert h2 == h1


def test_shim_file_is_not_hashed(tmp_path):
    up, repo_root = build_upstream_fixture(tmp_path)
    lint_clean(repo_root)
    h1, _, _ = snapshot(repo_root)

    shim = repo_root / "gen" / "up--foo" / "up__foo.py"
    shim.parent.mkdir(parents=True, exist_ok=True)
    shim.write_text("x = 1\n", encoding="utf-8")
    h2, _, _ = snapshot(repo_root)

    assert h2 == h1


def test_relocated_upstream_gives_same_hash(tmp_path):
    up, repo_root = build_upstream_fixture(tmp_path)
    lint_clean(repo_root)
    h1, _, _ = snapshot(repo_root)

    up2 = tmp_path / "elsewhere" / "up2"
    up2.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(up, up2)
    write_stand_in(repo_root, up2)
    h2, _, _ = snapshot(repo_root)

    assert h2 == h1