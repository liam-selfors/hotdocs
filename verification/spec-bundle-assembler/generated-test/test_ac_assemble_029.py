# hotdocs-criterion: sha256:f05b72dfd31a9059662816dbcdd20edec3cd89573bbffcf379fefe0099a3bbf5
import importlib.util
import shutil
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


def write_stand_in(repo_root, up_root):
    stand_in = repo_root / "gen" / "upstream-linker" / "upstream_linker.py"
    stand_in.parent.mkdir(parents=True, exist_ok=True)
    cache = stand_in.parent / "__pycache__"
    if cache.exists():
        shutil.rmtree(cache)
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
        "    return {" + repr("up") + ": {" + repr("distribution") + ": " + repr("upfoo") + ", "
        + repr("version") + ": " + repr("1.2") + ", "
        + repr("root") + ": Path(" + repr(str(up_root)) + ")}}\n"
    )
    stand_in.write_text(source, encoding="utf-8")


def build_fixture(tmp_path):
    up = tmp_path / "up"
    write_fixture(up, component_files("foo"))
    comp_md = up / "specs" / "components" / "foo" / "component.md"
    comp_md.write_text(comp_md.read_text(encoding="utf-8") + "\n## Scope\n\nOnly the fixture.\n", encoding="utf-8")
    foo_py = up / "gen" / "foo" / "foo.py"
    foo_py.parent.mkdir(parents=True, exist_ok=True)
    foo_py.write_text('def foo(x):\n    """Double x."""\n    return 2 * x\n', encoding="utf-8")

    repo_root = tmp_path / "proj"
    write_fixture(repo_root, component_files("app", depends_on='["up:comp-foo"]'))
    write_stand_in(repo_root, up)
    return up, repo_root


def replace_in(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def edit_interface(tmp_path, up, repo_root):
    replace_in(up / "specs" / "components" / "foo" / "interface" / "library.md", "foo(x: int)", "foo(y: int)")


def edit_code(tmp_path, up, repo_root):
    replace_in(up / "gen" / "foo" / "foo.py", "2 * x", "x + x")


def edit_requirement(tmp_path, up, repo_root):
    replace_in(up / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md", "2 * x", "3 * x")


def add_shim(tmp_path, up, repo_root):
    shim = repo_root / "gen" / "up--foo" / "up__foo.py"
    shim.parent.mkdir(parents=True, exist_ok=True)
    shim.write_text("x = 1\n", encoding="utf-8")


def move_upstream(tmp_path, up, repo_root):
    up2 = tmp_path / "elsewhere" / "up2"
    up2.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(up, up2)
    write_stand_in(repo_root, up2)


CASES = [
    # (edit, hash changes, spec part changes, dependency_code part changes)
    ("interface", edit_interface, True, True, False),
    ("code", edit_code, True, False, True),
    ("requirement", edit_requirement, False, None, None),
    ("shim", add_shim, False, None, None),
    ("moved", move_upstream, False, None, None),
]


@pytest.mark.parametrize("name,edit,hash_changes,spec_changes,code_changes", CASES, ids=[c[0] for c in CASES])
def test_ac_assemble_029(tmp_path, name, edit, hash_changes, spec_changes, code_changes):
    up, repo_root = build_fixture(tmp_path)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    before = spec_bundle_assembler.assemble("comp-app", repo_root)
    before_hash = field(before, "spec_bundle_hash")
    before_parts = dict(field(before, "spec_bundle_parts"))

    edit(tmp_path, up, repo_root)

    after = spec_bundle_assembler.assemble("comp-app", repo_root)
    after_hash = field(after, "spec_bundle_hash")
    after_parts = dict(field(after, "spec_bundle_parts"))

    if hash_changes:
        assert after_hash != before_hash
    else:
        assert after_hash == before_hash

    if spec_changes is True:
        assert after_parts["spec"] != before_parts["spec"]
    elif spec_changes is False:
        assert after_parts["spec"] == before_parts["spec"]

    if code_changes is True:
        assert after_parts["dependency_code"] != before_parts["dependency_code"]
    elif code_changes is False:
        assert after_parts["dependency_code"] == before_parts["dependency_code"]