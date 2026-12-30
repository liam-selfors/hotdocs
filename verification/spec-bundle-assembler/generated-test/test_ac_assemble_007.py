# hotdocs-criterion: sha256:4bdda42727baf8285481d33ff46a8d316e1edb38f53f7ff08b541286cf20a19f
"""AC-ASSEMBLE-007: spec_bundle_hash is the SHA-256 of R-ASSEMBLE-007's byte stream."""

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


def lint_clean(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def cut_sections(data, drop):
    """Remove each '## ' section for which drop(heading_line) is true."""
    lines = data.splitlines(keepends=True)
    out = []
    dropping = False
    for line in lines:
        if line.startswith(b"## "):
            dropping = drop(line)
        if not dropping:
            out.append(line)
    return b"".join(out)


def drop_target_sections(heading):
    name = heading.decode("utf-8")[3:].strip()
    return name in ("Rationale", "Open questions", "Change log")


def drop_dependency_sections(heading):
    name = heading.decode("utf-8")[3:].strip()
    return name != "Purpose"


def code_files(repo_root, rel_dir):
    root = repo_root / rel_dir
    result = []
    if not root.is_dir():
        return result
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(root).parts
        if p.name.startswith("."):
            continue
        if "__pycache__" in rel_parts:
            continue
        result.append(p.relative_to(repo_root).as_posix())
    return result


def md_files(repo_root, rel_dir):
    root = repo_root / rel_dir
    if not root.is_dir():
        return []
    return [p.relative_to(repo_root).as_posix() for p in root.rglob("*.md") if p.is_file()]


def expected_hash(repo_root, mode="cold"):
    target = "specs/components/bar/"
    dep = "specs/components/foo/"
    contributions = {}

    def add(rel, transform=None):
        path = repo_root / rel
        if not path.is_file():
            return
        data = path.read_bytes()
        if transform is not None:
            data = transform(data)
        contributions[rel] = data

    add(target + "component.md", lambda d: cut_sections(d, drop_target_sections))
    add(target + "constraints.md")
    for rel in md_files(repo_root, target + "requirements"):
        add(rel)
    for rel in md_files(repo_root, target + "interface"):
        add(rel)
    for rel in md_files(repo_root, target + "acceptance"):
        add(rel)
    add(dep + "component.md", lambda d: cut_sections(d, drop_dependency_sections))
    for rel in md_files(repo_root, dep + "interface"):
        add(rel)
    for rel in code_files(repo_root, "legacy/foo"):
        add(rel)
    add("specs/glossary.md")

    stream = mode.encode("utf-8") + b"\x00"
    for rel in sorted(contributions):
        stream += rel.encode("utf-8") + b"\x00" + contributions[rel] + b"\x00"
    return "sha256:" + hashlib.sha256(stream).hexdigest()


def build_corpus(repo_root):
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("bar", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    foo_py = repo_root / "legacy" / "foo" / "foo.py"
    foo_py.parent.mkdir(parents=True, exist_ok=True)
    foo_py.write_text("def foo(x): return 2 * x\n", encoding="utf-8")


def test_ac_assemble_007(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    lint_clean(repo_root)

    # Scenario 1: hash equals the stream the test builds itself.
    bundle = spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold")
    first = field(bundle, "spec_bundle_hash")
    assert first == expected_hash(repo_root, "cold")

    # Scenario 2: a manifest in the dependency's code directory changes nothing.
    (repo_root / "legacy" / "foo" / ".provenance.json").write_text(
        '{"anything": "at all"}\n', encoding="utf-8"
    )
    bundle2 = spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold")
    assert field(bundle2, "spec_bundle_hash") == first

    # Scenario 3: a dependency's code gaining a line changes the hash.
    foo_py = repo_root / "legacy" / "foo" / "foo.py"
    foo_py.write_text(foo_py.read_text(encoding="utf-8") + "# one more line\n", encoding="utf-8")
    bundle3 = spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold")
    assert field(bundle3, "spec_bundle_hash") != first