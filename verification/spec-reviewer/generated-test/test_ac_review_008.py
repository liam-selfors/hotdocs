# hotdocs-criterion: sha256:7f3714e61921c8742d8162e7569671a348ec8fba19b703d3a94518c2231b37c0
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _load_spec_linter():
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def _build_corpus(repo_root, assets_line):
    specs = repo_root / "specs"
    _write(
        specs / "glossary.md",
        "# Glossary\n"
        + "\n"
        + "- **Foo** — a test term.\n",
    )
    foo = specs / "components" / "foo"
    frontmatter = (
        "---\n"
        + "id: comp-foo\n"
        + "title: Foo\n"
        + "status: draft\n"
        + "owners: [team-a]\n"
        + "sealed: true\n"
        + "source_path: legacy/foo/\n"
        + "depends_on: []\n"
    )
    if assets_line is not None:
        frontmatter = frontmatter + assets_line + "\n"
    frontmatter = frontmatter + "---\n"
    _write(
        foo / "component.md",
        frontmatter
        + "\n"
        + "# Foo\n"
        + "\n"
        + "## Purpose\n"
        + "\n"
        + "Foo doubles a number.\n",
    )
    _write(
        foo / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        + "\n"
        + "**R-FOO-001** — `foo(x)` MUST return `2 * x`.\n",
    )
    _write(
        foo / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        + "\n"
        + "Covers: R-FOO-001\n"
        + "Kind: generated-test\n"
        + "\n"
        + "```gherkin\n"
        + "Given x = 2\n"
        + "When foo(x) is called\n"
        + "Then it returns 4\n"
        + "```\n",
    )
    _write(
        foo / "interface" / "library.md",
        "# Library\n"
        + "\n"
        + "```\n"
        + "foo(x: int) -> int\n"
        + "```\n",
    )
    _write(
        foo / "constraints.md",
        "# Constraints\n"
        + "\n"
        + "None.\n",
    )
    return foo


ASSETS_LINE = "assets: [javascript:static/app.js, javascript:static/b.js]"
BROKEN_ASSETS_LINE = "assets: [javascript:static/app.js, broken]"


def _first_corpus(repo_root, assets_line=ASSETS_LINE):
    foo = _build_corpus(repo_root, assets_line)
    _write(foo / "interface" / "assets" / "b.js.md", "# Asset b.js\n")
    return foo


def test_missing_asset_interface_reported(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _first_corpus(repo_root)
    assert _load_spec_linter().lint(None, repo_root).hard_failures == 0

    report = spec_reviewer.check(["AC-FOO-001"], repo_root)
    findings = list(field(report, "findings"))
    assert len(findings) == 1
    f = findings[0]
    assert field(f, "criterion_id") == "comp-foo"
    assert field(f, "kind") == "asset_interface_missing"
    assert field(f, "token") == "static/app.js"
    assert field(f, "message") == (
        "`static/app.js` has no interface file "
        "specs/components/foo/interface/assets/app.js.md"
    )


def test_no_finding_when_every_asset_has_interface(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    foo = _first_corpus(repo_root)
    _write(foo / "interface" / "assets" / "app.js.md", "# Asset app.js\n")
    assert _load_spec_linter().lint(None, repo_root).hard_failures == 0

    report = spec_reviewer.check(["comp-foo"], repo_root)
    assert list(field(report, "findings")) == []


def test_asset_finding_comes_on_early_lint_failure_return(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _first_corpus(repo_root, BROKEN_ASSETS_LINE)

    report = spec_reviewer.check(["comp-foo"], repo_root)
    lint_findings = list(field(report, "lint_findings"))
    assert any(field(lf, "severity") == "fail" for lf in lint_findings)
    assert list(field(report, "criteria_checked")) == []
    findings = list(field(report, "findings"))
    assert len(findings) == 1
    assert field(findings[0], "kind") == "asset_interface_missing"
    assert field(findings[0], "token") == "static/app.js"


def test_no_assets_line_gives_no_finding(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_corpus(repo_root, None)
    assert _load_spec_linter().lint(None, repo_root).hard_failures == 0

    report = spec_reviewer.check(["comp-foo"], repo_root)
    assert list(field(report, "findings")) == []