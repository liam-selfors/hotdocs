# hotdocs-criterion: sha256:bdf5fa88d7d77ab2a038b8ef9ab3759f117e94837093b8de7759cadc5d639fae
import dataclasses
import importlib.util
import sys
from pathlib import Path

import spec_bundle_assembler


PDF_TEXT = "# FIXTURE_MARK_7\ndef minimal_pdf():\n    return b'%PDF'\n"
NET_TEXT = "PORT = 0\n"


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


def lint_ok(repo_root):
    gen = next(p for p in Path(spec_bundle_assembler.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def build(repo_root, with_pdf=True, with_net=True):
    files = component_files("foo")
    fx = "specs/components/foo/acceptance/fixtures/"
    if with_pdf:
        files[fx + "pdf.py"] = PDF_TEXT
    if with_net:
        files[fx + "a_net.py"] = NET_TEXT
    write_fixture(repo_root, files)


def section(name, text):
    return "\n## Fixture: hotdocs_fixtures." + name + "\n\nImport it; never copy it.\n\n" + text


def walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            if isinstance(k, str):
                yield k
            yield from walk_strings(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from walk_strings(v)


def bundle_values(bundle):
    if isinstance(bundle, dict):
        return list(bundle.values())
    if dataclasses.is_dataclass(bundle):
        return [getattr(bundle, f.name) for f in dataclasses.fields(bundle)]
    return [v for k, v in vars(bundle).items() if not k.startswith("_")]


def test_ac_assemble_032_fixtures_in_criterion_bundle_not_spec_bundle(tmp_path):
    repo_root = tmp_path / "with"
    build(repo_root)
    lint_ok(repo_root)

    cb = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert dict(field(cb, "fixtures")) == {"a_net": NET_TEXT, "pdf": PDF_TEXT}
    testing = field(cb, "testing")
    assert testing.endswith(section("a_net", NET_TEXT) + section("pdf", PDF_TEXT))

    b = spec_bundle_assembler.assemble("comp-foo", repo_root)
    for value in bundle_values(b):
        for s in walk_strings(value):
            assert "FIXTURE_MARK_7" not in s
            assert "hotdocs_fixtures" not in s

    other = tmp_path / "without_pdf"
    build(other, with_pdf=False)
    b2 = spec_bundle_assembler.assemble("comp-foo", other)
    assert field(b, "spec_bundle_hash") != field(b2, "spec_bundle_hash")
    assert field(b, "spec_bundle_parts")["dependency_code"] == field(b2, "spec_bundle_parts")["dependency_code"]


def test_ac_assemble_032_no_fixtures_directory(tmp_path):
    repo_root = tmp_path / "none"
    build(repo_root, with_pdf=False, with_net=False)
    assert not (repo_root / "specs" / "components" / "foo" / "acceptance" / "fixtures").exists()

    cb = spec_bundle_assembler.assemble_criterion("comp-foo", "AC-FOO-001", repo_root)
    assert dict(field(cb, "fixtures")) == {}
    assert "## Fixture:" not in field(cb, "testing")