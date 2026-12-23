# hotdocs-criterion: sha256:a91729cff95074e325f23c58e1dc5389e9446750d170e9974d6f0f1063f83434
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


FOO_CODE = "def foo(x): return 2 * x\n"


def build_corpus(repo_root):
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("bar", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    code = repo_root / "legacy" / "foo" / "foo.py"
    code.parent.mkdir(parents=True, exist_ok=True)
    code.write_text(FOO_CODE, encoding="utf-8")


def _cut_sections(data, keep):
    """Cut every '## ' section whose heading name fails keep(name)."""
    out = []
    cutting = False
    for line in data.splitlines(keepends=True):
        if line.startswith(b"## "):
            name = line[3:].rstrip(b"\r\n").strip().decode("utf-8")
            cutting = not keep(name)
        if not cutting:
            out.append(line)
    return b"".join(out)


def _md_under(repo_root, rel_dir):
    d = repo_root / rel_dir
    if not d.is_dir():
        return []
    return [p.relative_to(repo_root).as_posix() for p in d.rglob("*.md") if p.is_file()]


def _code_files(repo_root, rel_dir):
    d = repo_root / rel_dir
    if not d.is_dir():
        return []
    result = []
    for p in d.rglob("*"):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(d).parts
        if p.name.startswith("."):
            continue
        if "__pycache__" in rel_parts:
            continue
        result.append(p.relative_to(repo_root).as_posix())
    return result


def expected_hash(repo_root, mode="cold"):
    target = "specs/components/bar/"
    dep = "specs/components/foo/"
    entries = {}

    target_cut = {"Rationale", "Open questions", "Change log"}
    entries[target + "component.md"] = lambda b: _cut_sections(b, lambda n: n not in target_cut)
    for rel in [target + "constraints.md"]:
        entries[rel] = None
    for rel in _md_under(repo_root, target + "requirements"):
        entries[rel] = None
    for rel in _md_under(repo_root, target + "interface"):
        entries[rel] = None
    for rel in _md_under(repo_root, target + "acceptance"):
        entries[rel] = None

    entries[dep + "component.md"] = lambda b: _cut_sections(b, lambda n: n == "Purpose")
    for rel in _md_under(repo_root, dep + "interface"):
        entries[rel] = None
    for rel in _code_files(repo_root, "legacy/foo"):
        entries[rel] = None

    entries["specs/glossary.md"] = None

    stream = mode.encode("utf-8") + b"\0"
    for rel in sorted(entries):
        path = repo_root / rel
        if not path.is_file():
            continue
        data = path.read_bytes()
        transform = entries[rel]
        if transform is not None:
            data = transform(data)
        stream += rel.encode("utf-8") + b"\0" + data + b"\0"
    return "sha256:" + hashlib.sha256(stream).hexdigest()


def test_spec_bundle_hash_matches_defined_stream(tmp_path):
    repo_root = tmp_path
    build_corpus(repo_root)
    lint_clean(repo_root)

    bundle = spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold")
    assert field(bundle, "spec_bundle_hash") == expected_hash(repo_root, "cold")


def test_provenance_manifest_in_code_dir_leaves_hash_unchanged(tmp_path):
    repo_root = tmp_path
    build_corpus(repo_root)
    lint_clean(repo_root)

    before = field(spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold"), "spec_bundle_hash")
    (repo_root / "legacy" / "foo" / ".provenance.json").write_text(
        '{"anything": "at all"}\n', encoding="utf-8"
    )
    after = field(spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold"), "spec_bundle_hash")
    assert after == before


def test_dependency_code_change_changes_hash(tmp_path):
    repo_root = tmp_path
    build_corpus(repo_root)
    lint_clean(repo_root)

    before = field(spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold"), "spec_bundle_hash")
    code = repo_root / "legacy" / "foo" / "foo.py"
    code.write_text(FOO_CODE + "# an extra line\n", encoding="utf-8")
    after = field(spec_bundle_assembler.assemble("comp-bar", repo_root, mode="cold"), "spec_bundle_hash")
    assert after != before