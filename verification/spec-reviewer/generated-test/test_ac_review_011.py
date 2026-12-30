# hotdocs-criterion: sha256:e952a4b74b12f03ab8fa968253574dcbdd6c5fe8b1c785ea98333d4330a7efb3
import importlib.util
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    specs = repo_root / "specs"
    write(
        specs / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Foo** \u2014 a test term.\n",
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
        "**R-FOO-001** \u2014 `foo(x)` MUST return `2 * x`.\n",
    )
    write(
        foo / "acceptance" / "AC-FOO-001.md",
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
        foo / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "foo(x: int) -> int\n"
        "```\n",
    )
    write(
        foo / "constraints.md",
        "# Constraints\n"
        "\n"
        "None.\n",
    )


def plant_assembler(repo_root, log_path):
    source = (
        "from pathlib import Path\n"
        "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def assemble(component_id, repo_root, mode=" + repr("cold") + "):\n"
        "    raise Exception(" + repr("unknown asset kind: css") + ")\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG_PATH, " + repr("a") + ", encoding=" + repr("utf-8") + ") as fh:\n"
        "        fh.write(str(component_id) + " + repr(" ") + " + str(criterion_id) + " + repr("\n") + ")\n"
        "    raise Exception(" + repr("unknown asset kind: css") + ")\n"
        "\n"
        "\n"
        "def criterion_headers(component_id, repo_root):\n"
        "    return {}\n"
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        source,
    )


def assert_lint_clean(repo_root):
    gen = next(
        p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen"
    )
    base = gen / "spec-linter"
    path = (
        base / "spec_linter.py"
        if (base / "spec_linter.py").is_file()
        else base / "spec_linter" / "__init__.py"
    )
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def test_ac_review_011_bundle_unavailable(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    log_path = tmp_path / "assembler_calls.log"
    plant_assembler(repo_root, log_path)

    assert_lint_clean(repo_root)

    report = spec_reviewer.check(["comp-foo"], repo_root)

    findings = field(report, "findings")
    assert len(findings) == 1
    finding = findings[0]
    assert field(finding, "criterion_id") == "AC-FOO-001"
    assert field(finding, "kind") == "bundle_unavailable"
    assert field(finding, "token") == ""
    assert (
        field(finding, "message")
        == "AC-FOO-001: its bundle cannot be built: unknown asset kind: css"
    )
    assert dict(field(report, "writable")) == {"AC-FOO-001": None}

    # the stand-in assembler was the one called
    assert log_path.is_file()
    lines = [l for l in log_path.read_text(encoding="utf-8").splitlines() if l]
    assert lines
    assert any("AC-FOO-001" in l for l in lines)

    code = spec_reviewer.main(["comp-foo", "--repo-root", str(repo_root)])
    assert code == 1