# hotdocs-criterion: sha256:8a6bdaacf479c20ddab8ff23d89dc22122cb990305d376b1ba84f69430acb2ad
import importlib.util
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


def build_corpus(repo_root):
    files = {}
    files.update(component_files("foo"))
    files.update(component_files("bar", depends_on="[comp-foo]"))
    files.update(component_files("other"))
    write_fixture(repo_root, files)


def add_citing_line(repo_root, slug):
    path = repo_root / "specs" / "components" / slug / "component.md"
    text = path.read_text(encoding="utf-8")
    if not text.endswith("\n"):
        text += "\n"
    text += "This follows `D1`.\n"
    path.write_text(text, encoding="utf-8")


def fail_findings_under(report, prefix):
    out = []
    for finding in field(report, "findings"):
        if field(finding, "severity") != "fail":
            continue
        file = field(finding, "file") or ""
        if file.startswith(prefix):
            out.append(finding)
    return out


def test_hard_fail_in_unrelated_component_does_not_stop_assembly(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    add_citing_line(repo_root, "other")

    report = spec_linter.lint(None, repo_root)
    assert report.hard_failures > 0
    assert fail_findings_under(report, "specs/components/other/")

    bundle = spec_bundle_assembler.assemble("comp-bar", repo_root=repo_root, mode="cold")
    assert bundle is not None
    assert field(bundle, "component_id") == "comp-bar"


def test_hard_fail_in_dependency_stops_assembly(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    add_citing_line(repo_root, "foo")

    report = spec_linter.lint(None, repo_root)
    assert report.hard_failures > 0
    assert fail_findings_under(report, "specs/components/foo/")

    with pytest.raises(spec_bundle_assembler.PreconditionFailure) as excinfo:
        spec_bundle_assembler.assemble("comp-bar", repo_root=repo_root, mode="cold")

    message = str(excinfo.value)
    assert message.startswith("corpus is not lint-clean: specs/components/foo/component.md:"), message
    assert "R-LINT-024" in message, message