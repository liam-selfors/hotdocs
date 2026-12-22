# hotdocs-criterion: sha256:3284c533154d670acec92566e3a172134c2fafc4cff47f2c2ed656e36c7c746d
"""AC-ASSEMBLE-007: spec_bundle_hash is sha256 over the stream R-ASSEMBLE-007 defines."""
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


def cut_sections(data, keep):
    """Cut every `## ` section whose heading is not in keep (bytes in, bytes out)."""
    out = []
    cutting = False
    for line in data.splitlines(keepends=True):
        if line.startswith(b"## "):
            name = line.decode("utf-8").rstrip("\r\n")
            cutting = not keep(name)
        if not cutting:
            out.append(line)
    return b"".join(out)


def target_component_md(data):
    dropped = {"## Rationale", "## Open questions", "## Change log"}
    return cut_sections(data, lambda name: name.strip() not in dropped)


def dependency_component_md(data):
    return cut_sections(data, lambda name: name.strip() == "## Purpose")


def md_files_under(repo_root, rel_dir):
    root = repo_root / rel_dir
    if not root.is_dir():
        return []
    return [p.relative_to(repo_root).as_posix() for p in root.rglob("*.md") if p.is_file()]


def code_files_under(repo_root, rel_dir):
    root = repo_root / rel_dir
    if not root.is_dir():
        return []
    result = []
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


def expected_hash(repo_root, mode="cold"):
    transforms = {}
    paths = set()

    target = "specs/components/bar/"
    transforms[target + "component.md"] = target_component_md
    paths.add(target + "component.md")
    paths.add(target + "constraints.md")
    paths.update(md_files_under(repo_root, target + "requirements"))
    paths.update(md_files_under(repo_root, target + "interface"))
    paths.update(md_files_under(repo_root, target + "acceptance"))

    dep = "specs/components/foo/"
    transforms[dep + "component.md"] = dependency_component_md
    paths.add(dep + "component.md")
    paths.update(md_files_under(repo_root, dep + "interface"))
    paths.update(code_files_under(repo_root, "legacy/foo"))

    paths.add("specs/glossary.md")

    stream = bytearray(mode.encode("utf-8") + b"\x00")
    for rel in sorted(paths):
        path = repo_root / rel
        if not path.is_file():
            continue
        data = path.read_bytes()
        if rel in transforms:
            data = transforms[rel](data)
        stream += rel.encode("utf-8") + b"\x00" + data + b"\x00"
    return "sha256:" + hashlib.sha256(bytes(stream)).hexdigest()


def build(repo_root):
    files = dict(component_files("foo"))
    files.update(component_files("bar", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    code = repo_root / "legacy" / "foo" / "foo.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_text("def foo(x): return 2 * x\n", encoding="utf-8")
    return code


def test_ac_assemble_007(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    code = build(repo_root)
    lint_clean(repo_root)

    want = expected_hash(repo_root, "cold")
    bundle = spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold")
    first = field(bundle, "spec_bundle_hash")
    assert first == want

    # A manifest written into the dependency's code directory changes nothing.
    (repo_root / "legacy" / "foo" / ".provenance.json").write_text(
        '{"anything": true}\n', encoding="utf-8"
    )
    bundle = spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold")
    assert field(bundle, "spec_bundle_hash") == first

    # A change to the dependency's code changes the hash.
    with code.open("a", encoding="utf-8") as fh:
        fh.write("# one more line\n")
    bundle = spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold")
    assert field(bundle, "spec_bundle_hash") != first