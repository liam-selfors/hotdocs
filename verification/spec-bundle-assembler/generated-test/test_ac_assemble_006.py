# hotdocs-criterion: sha256:9d7b6b0aecc7a618cab09cea8e358eb5e451d0e5e23467f38620ac9ddd394cd8
import importlib.util
import io
import json
import sys
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

import spec_bundle_assembler


FIELDS = [
    "component_id",
    "spec_bundle_hash",
    "spec",
    "interface",
    "constraints",
    "dependency_interfaces",
    "dependency_context",
    "dependency_usage",
    "vars",
    "glossary",
    "hint_code",
    "spec_bundle_parts",
]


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


def lint_fixture(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def snapshot_corpus(repo_root):
    return {
        str(p.relative_to(repo_root)): p.read_bytes()
        for p in sorted(repo_root.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts and ".hotdocs" not in p.parts
    }


def bundle_bytes(bundle):
    data = {name: field(bundle, name) for name in FIELDS}
    return json.dumps(data, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")


def build(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("baz", depends_on="[comp-foo]"))
    write_fixture(repo_root, files)
    lint_fixture(repo_root)
    return repo_root


def test_assemble_twice_is_byte_identical(tmp_path):
    repo_root = build(tmp_path)
    before = snapshot_corpus(repo_root)

    first = spec_bundle_assembler.assemble("comp-baz", repo_root)
    second = spec_bundle_assembler.assemble("comp-baz", repo_root)

    # The corpus really was unchanged between the two runs.
    assert snapshot_corpus(repo_root) == before

    assert field(first, "component_id") == "comp-baz"
    assert field(first, "spec_bundle_hash") == field(second, "spec_bundle_hash")
    for name in FIELDS:
        assert field(first, name) == field(second, name), name
    assert bundle_bytes(first) == bundle_bytes(second)


def test_assemble_twice_is_byte_identical_for_leaf_component(tmp_path):
    repo_root = build(tmp_path)

    first = spec_bundle_assembler.assemble("comp-foo", repo_root)
    second = spec_bundle_assembler.assemble("comp-foo", repo_root)

    assert bundle_bytes(first) == bundle_bytes(second)


def run_cli(argv):
    out = io.StringIO()
    err = io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = spec_bundle_assembler.main(argv)
    return code, out.getvalue().encode("utf-8")


def test_cli_json_twice_is_byte_identical(tmp_path):
    repo_root = build(tmp_path)
    argv = ["comp-baz", "--format=json", "--repo-root=" + str(repo_root)]

    code1, out1 = run_cli(list(argv))
    code2, out2 = run_cli(list(argv))

    assert code1 == 0
    assert code2 == 0
    assert out1 == out2
    doc = json.loads(out1.decode("utf-8"))
    assert doc["component_id"] == "comp-baz"