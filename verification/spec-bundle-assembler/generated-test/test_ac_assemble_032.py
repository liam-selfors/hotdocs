# hotdocs-criterion: sha256:f24451cc690fffe351c934b36671047733f73be5406528cbe39072a5860d87da
import dataclasses
import importlib.util
import sys
from pathlib import Path

import spec_bundle_assembler


PDF_TEXT = "# FIXTURE_MARK_7\ndef minimal_pdf():\n    return b'%PDF'\n"
NET_TEXT = "PORT = 0\n"
FIXTURES_DIR = "specs/components/foo/acceptance/fixtures/"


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


def build(repo_root, with_pdf=True, with_net=True):
    files = dict(component_files("foo"))
    if with_pdf:
        files[FIXTURES_DIR + "pdf.py"] = PDF_TEXT
    if with_net:
        files[FIXTURES_DIR + "a_net.py"] = NET_TEXT
    write_fixture(repo_root, files)
    lint_clean(repo_root)
    return repo_root


def section(name, text):
    return "\n## Fixture: hotdocs_fixtures." + name + "\n\nImport it; never copy it.\n\n" + text


def bundle_values(b):
    if isinstance(b, dict):
        return list(b.values())
    if dataclasses.is_dataclass(b):
        return [getattr(b, f.name) for f in dataclasses.fields(b)]
    return [b[k] for k in b.keys()]


def test_criterion_bundle_carries_fixtures(tmp_path):
    repo_root = build(tmp_path / "repo")
    cb = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert dict(field(cb, "fixtures")) == {"a_net": NET_TEXT, "pdf": PDF_TEXT}
    expected_tail = section("a_net", NET_TEXT) + section("pdf", PDF_TEXT)
    assert field(cb, "testing").endswith(expected_tail)


def test_spec_bundle_never_holds_fixture_text(tmp_path):
    repo_root = build(tmp_path / "repo")
    b = spec_bundle_assembler.assemble("comp-foo", repo_root)
    for value in bundle_values(b):
        if isinstance(value, str):
            assert "FIXTURE_MARK_7" not in value
            assert "hotdocs_fixtures" not in value
        elif isinstance(value, dict):
            for inner in value.values():
                text = inner if isinstance(inner, str) else repr(inner)
                assert "FIXTURE_MARK_7" not in text
                assert "hotdocs_fixtures" not in text


def test_fixture_changes_spec_hash_not_dependency_code(tmp_path):
    with_pdf = build(tmp_path / "with")
    without_pdf = build(tmp_path / "without", with_pdf=False)
    b1 = spec_bundle_assembler.assemble("comp-foo", with_pdf)
    b2 = spec_bundle_assembler.assemble("comp-foo", without_pdf)
    assert field(b1, "spec_bundle_hash") != field(b2, "spec_bundle_hash")
    parts1 = field(b1, "spec_bundle_parts")
    parts2 = field(b2, "spec_bundle_parts")
    assert parts1["dependency_code"] == parts2["dependency_code"]


def test_no_fixtures_directory_means_no_fixtures(tmp_path):
    repo_root = build(tmp_path / "repo", with_pdf=False, with_net=False)
    assert not (repo_root / FIXTURES_DIR).exists()
    cb = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert dict(field(cb, "fixtures")) == {}
    assert "## Fixture:" not in field(cb, "testing")