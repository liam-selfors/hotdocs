# hotdocs-criterion: sha256:59ed17967c3fde56febe8e7347ac6d973e050afc33633249606a3e657881d14b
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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    specs = repo_root / "specs"
    write(
        specs / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Foo** — a test term.\n",
    )
    foo = specs / "components" / "foo"
    write(
        foo / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "depends_on: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo doubles a number.\n",
    )
    write(
        foo / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — `foo(x)` MUST return `2 * x`, so `foo(2)` returns `4`, "
        "and it accepts `--opt=<v>`.\n",
    )
    write(
        foo / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x = `7` and `--slow`\n"
        "When foo(x) is called with `--opt=<v>`\n"
        "Then it returns `4`, and `--fast` and `foo` are honored,\n"
        "  and `--fast` again\n"
        "```\n",
    )
    write(
        foo / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "foo(x: int) -> int\n"
        "```\n"
        "\n"
        "`foo(2)` returns `4`; `foo` accepts `--opt=<v>`.\n",
    )
    write(
        foo / "constraints.md",
        "# Constraints\n"
        "\n"
        "None.\n",
    )


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_ac_review_003_invisible_reference_from_when_and_then_only(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)

    # Sanity: the visible texts never mention the tokens that must be reported or skipped.
    visible = (
        (repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md").read_text(encoding="utf-8")
        + (repo_root / "specs" / "components" / "foo" / "interface" / "library.md").read_text(encoding="utf-8")
    )
    assert "--fast" not in visible
    assert "--slow" not in visible
    assert "7" not in visible
    assert "foo" in visible and "4" in visible and "--opt=" in visible

    assert_lint_clean(repo_root)

    report = spec_reviewer.check(["AC-FOO-001"], repo_root)

    findings = list(field(report, "findings"))
    assert len(findings) == 1, findings
    finding = findings[0]
    assert field(finding, "criterion_id") == "AC-FOO-001"
    assert field(finding, "kind") == "invisible_reference"
    assert field(finding, "token") == "--fast"
    assert field(finding, "message") == (
        "`--fast` appears in AC-FOO-001 but not in what its test author sees"
    )

    assert dict(field(report, "writable")) == {"AC-FOO-001": None}
    assert list(field(report, "gaps")) == []
    assert field(report, "degraded") is True