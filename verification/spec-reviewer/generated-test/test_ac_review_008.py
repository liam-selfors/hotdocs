# hotdocs-criterion: sha256:edfb6932f8a598c610b7e4606a494001eec6f240ef83c25157246a1b5a0d3630
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def load_spec_linter():
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def assert_lint_clean(repo_root):
    spec_linter = load_spec_linter()
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root, assets_line=None, asset_files=()):
    repo_root.mkdir(parents=True, exist_ok=True)
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Foo** \u2014 a test term.\n",
    )
    comp = repo_root / "specs" / "components" / "foo"
    frontmatter = (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "depends_on: []\n"
    )
    if assets_line is not None:
        frontmatter = frontmatter + assets_line + "\n"
    frontmatter = frontmatter + "---\n"
    write(
        comp / "component.md",
        frontmatter
        + "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo doubles a number.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** \u2014 `foo(x)` MUST return `2 * x`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = 2\n"
        "When foo(x) is called\n"
        "Then it returns 4\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "foo(x: int) -> int\n"
        "```\n",
    )
    write(
        comp / "constraints.md",
        "# Constraints\n"
        "\n"
        "None.\n",
    )
    for name in asset_files:
        write(
            comp / "interface" / "assets" / (name + ".md"),
            "# Asset " + name + "\n",
        )
    return repo_root


ASSETS_LINE = "assets: [javascript:static/app.js, javascript:static/b.js]"
BROKEN_ASSETS_LINE = "assets: [javascript:static/app.js, broken]"
EXPECTED_MESSAGE = (
    "`static/app.js` has no interface file "
    "specs/components/foo/interface/assets/app.js.md"
)


def test_missing_asset_interface_reported_for_criterion_target(tmp_path):
    repo_root = build_corpus(tmp_path / "repo", ASSETS_LINE, ("b.js",))
    assert_lint_clean(repo_root)

    report = spec_reviewer.check(["AC-FOO-001"], repo_root)
    findings = list(field(report, "findings"))

    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "criterion_id") == "comp-foo"
    assert field(finding, "kind") == "asset_interface_missing"
    assert field(finding, "token") == "static/app.js"
    assert field(finding, "message") == EXPECTED_MESSAGE


def test_no_finding_when_every_asset_has_interface_file(tmp_path):
    repo_root = build_corpus(tmp_path / "repo", ASSETS_LINE, ("b.js", "app.js"))
    assert_lint_clean(repo_root)

    report = spec_reviewer.check(["comp-foo"], repo_root)
    findings = list(field(report, "findings"))

    assert findings == []


def test_asset_finding_present_on_early_lint_failure_return(tmp_path):
    repo_root = build_corpus(tmp_path / "repo", BROKEN_ASSETS_LINE, ("b.js",))

    report = spec_reviewer.check(["comp-foo"], repo_root)

    lint_findings = list(field(report, "lint_findings"))
    assert any(field(f, "severity") == "fail" for f in lint_findings), lint_findings
    assert list(field(report, "criteria_checked")) == []

    findings = list(field(report, "findings"))
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "kind") == "asset_interface_missing"
    assert field(finding, "token") == "static/app.js"


def test_no_assets_line_gives_no_findings(tmp_path):
    repo_root = build_corpus(tmp_path / "repo")
    assert_lint_clean(repo_root)

    report = spec_reviewer.check(["comp-foo"], repo_root)
    findings = list(field(report, "findings"))

    assert findings == []