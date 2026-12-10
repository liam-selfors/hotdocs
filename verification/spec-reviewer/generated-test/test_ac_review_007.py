# hotdocs-criterion: sha256:191a87514b016cd3420c653cba3a2e1995500241a2f46badd464f8eadf71aeca
import importlib.util
import json
import sys
from pathlib import Path

import spec_reviewer


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n"
        "\n"
        "- **Foo** \u2014 a test term.\n",
    )
    comp = repo_root / "specs" / "components" / "foo"
    write(
        comp / "component.md",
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
        "When foo(x) is called with `--fast`\n"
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


def assert_lint_clean(repo_root):
    gen = next(p for p in Path(spec_reviewer.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    assert spec_linter.lint(None, repo_root).hard_failures == 0


def make_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_corpus(repo_root)
    assert_lint_clean(repo_root)
    return repo_root


def test_json_format_reports_invisible_flag(tmp_path, capsys):
    repo_root = make_repo(tmp_path)
    capsys.readouterr()

    code = spec_reviewer.main(["comp-foo", "--format=json", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out

    assert code == 0
    doc = json.loads(out)
    findings = field(doc, "findings")
    matching = [f for f in findings if field(f, "token") == "--fast"]
    assert len(matching) == 1


def test_strict_text_summary(tmp_path, capsys):
    repo_root = make_repo(tmp_path)
    capsys.readouterr()

    code = spec_reviewer.main(["comp-foo", "--strict", "--repo-root", str(repo_root)])
    out = capsys.readouterr().out

    assert code == 1
    lines = [line for line in out.rstrip("\n").splitlines()]
    assert lines, "expected output on stdout"
    assert lines[-1] == "1 criteria checked, 1 findings, 0 gaps"


def test_usage_errors(tmp_path, capsys, monkeypatch):
    repo_root = make_repo(tmp_path)
    monkeypatch.chdir(repo_root)
    capsys.readouterr()

    cases = [
        ["AC-FOO-404", "--repo-root=" + str(repo_root)],
        ["comp-foo", "--format=bogus"],
        ["comp-foo", "--model"],
        [],
    ]
    for argv in cases:
        code = spec_reviewer.main(list(argv))
        captured = capsys.readouterr()
        assert code == 2, argv
        err_lines = captured.err.splitlines()
        assert err_lines, argv
        assert err_lines[0].startswith("usage error: "), (argv, captured.err)
        assert "Traceback" not in captured.err, argv
        assert "Traceback" not in captured.out, argv