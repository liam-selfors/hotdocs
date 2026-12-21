# hotdocs-criterion: sha256:d2d8f6dff83e01dd95e2edec64f6f0ded9a040fd1cad248722a4579eca57677a
import hashlib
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


FOO_CODE = "def foo(x): return 2 * x\n"


def _lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def _build(repo_root):
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("bar", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    code = repo_root / "legacy" / "foo" / "foo.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_bytes(FOO_CODE.encode("utf-8"))
    _lint_clean(repo_root)


def _cut(raw, drop):
    """Remove each '## ' section whose name drop(name) is true."""
    lines = raw.decode("utf-8").splitlines(keepends=True)
    out = []
    skipping = False
    for line in lines:
        if line.startswith("## "):
            skipping = drop(line[3:].strip())
        if not skipping:
            out.append(line)
    return "".join(out).encode("utf-8")


def _md_under(repo_root, rel_dir):
    root = repo_root / rel_dir
    if not root.is_dir():
        return []
    return [p.relative_to(repo_root).as_posix() for p in root.rglob("*.md") if p.is_file()]


def _code_under(repo_root, rel_dir):
    root = repo_root / rel_dir
    if not root.is_dir():
        return []
    result = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if p.name.startswith("."):
            continue
        if "__pycache__" in rel.parts:
            continue
        result.append(p.relative_to(repo_root).as_posix())
    return result


def _expected_hash(repo_root, mode="cold"):
    contents = {}

    bar_cm = "specs/components/bar/component.md"
    p = repo_root / bar_cm
    if p.is_file():
        contents[bar_cm] = _cut(
            p.read_bytes(),
            lambda name: name in ("Rationale", "Open questions", "Change log"),
        )
    for rel in ["specs/components/bar/constraints.md"]:
        if (repo_root / rel).is_file():
            contents[rel] = (repo_root / rel).read_bytes()
    for d in ("specs/components/bar/requirements", "specs/components/bar/interface",
              "specs/components/bar/acceptance"):
        for rel in _md_under(repo_root, d):
            contents[rel] = (repo_root / rel).read_bytes()

    foo_cm = "specs/components/foo/component.md"
    p = repo_root / foo_cm
    if p.is_file():
        contents[foo_cm] = _cut(p.read_bytes(), lambda name: name != "Purpose")
    for rel in _md_under(repo_root, "specs/components/foo/interface"):
        contents[rel] = (repo_root / rel).read_bytes()
    for rel in _code_under(repo_root, "legacy/foo"):
        contents[rel] = (repo_root / rel).read_bytes()

    glossary = "specs/glossary.md"
    if (repo_root / glossary).is_file():
        contents[glossary] = (repo_root / glossary).read_bytes()

    stream = mode.encode("utf-8") + b"\x00"
    for rel in sorted(contents):
        stream += rel.encode("utf-8") + b"\x00" + contents[rel] + b"\x00"
    return "sha256:" + hashlib.sha256(stream).hexdigest()


def test_hash_matches_defined_stream(tmp_path):
    repo_root = tmp_path
    _build(repo_root)
    bundle = spec_bundle_assembler.assemble("comp-bar", repo_root, "cold")
    assert field(bundle, "spec_bundle_hash") == _expected_hash(repo_root, "cold")


def test_manifest_in_code_directory_changes_nothing(tmp_path):
    repo_root = tmp_path
    _build(repo_root)
    before = field(spec_bundle_assembler.assemble("comp-bar", repo_root, "cold"), "spec_bundle_hash")
    (repo_root / "legacy" / "foo" / ".provenance.json").write_text(
        '{"anything": "at all"}\n', encoding="utf-8"
    )
    after = field(spec_bundle_assembler.assemble("comp-bar", repo_root, "cold"), "spec_bundle_hash")
    assert after == before


def test_dependency_code_change_changes_hash(tmp_path):
    repo_root = tmp_path
    _build(repo_root)
    before = field(spec_bundle_assembler.assemble("comp-bar", repo_root, "cold"), "spec_bundle_hash")
    code = repo_root / "legacy" / "foo" / "foo.py"
    code.write_bytes(code.read_bytes() + b"# an added line\n")
    after = field(spec_bundle_assembler.assemble("comp-bar", repo_root, "cold"), "spec_bundle_hash")
    assert after != before