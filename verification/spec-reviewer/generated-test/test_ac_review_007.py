# hotdocs-criterion: sha256:a35dea856a21128ce2374264a6573c8e747890c9d247d4527d32af5d19e9052e
import importlib.util
import json
import sys
from pathlib import Path

import pytest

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
        "**R-FOO-001** — `foo(x)` MUST return `2 * x`.\n",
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
        "Then it returns 4 with `--fast`\n"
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


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def linter_path_in(base):
    flat = base / "spec_linter.py"
    if flat.is_file():
        return flat
    pkg = base / "spec_linter" / "__init__.py"
    if pkg.is_file():
        return pkg
    return None


def find_spec_linter():
    module_file = Path(spec_reviewer.__file__).resolve()
    candidates = []
    for p in module_file.parents:
        if p.name == "gen":
            candidates.append(p / "spec-linter")
            break
    for p in module_file.parents:
        candidates.append(p / "gen" / "spec-linter")
    cwd = Path.cwd().resolve()
    for p in [cwd] + list(cwd.parents):
        candidates.append(p / "gen" / "spec-linter")
    for base in candidates:
        path = linter_path_in(base)
        if path is not None:
            return path
    return None


@pytest.fixture
def repo_root(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    build_corpus(root)
    path = find_spec_linter()
    if path is not None:
        spec_linter = load_module(path, "spec_linter")
        assert spec_linter.lint(None, root).hard_failures == 0
    return root


def test_json_format_reports_the_one_finding(repo_root, capsys):
    code = spec_reviewer.main(["comp-foo", "--format=json", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 0
    doc = json.loads(out)
    findings = doc["findings"]
    assert len(findings) == 1
    assert findings[0]["token"] == "--fast"


def test_strict_text_returns_one_with_summary(repo_root, capsys):
    code = spec_reviewer.main(["comp-foo", "--strict", "--repo-root", str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    lines = out.rstrip("\n").splitlines()
    assert lines, "no stdout"
    assert lines[-1].rstrip() == "1 criteria checked, 1 findings, 0 gaps"


@pytest.mark.parametrize(
    "argv_kind",
    ["unknown_target", "bogus_format", "model_without_value", "empty"],
)
def test_usage_errors_return_two(repo_root, capsys, monkeypatch, argv_kind):
    monkeypatch.chdir(repo_root)
    if argv_kind == "unknown_target":
        argv = ["AC-FOO-404", "--repo-root=" + str(repo_root)]
    elif argv_kind == "bogus_format":
        argv = ["comp-foo", "--format=bogus"]
    elif argv_kind == "model_without_value":
        argv = ["comp-foo", "--model"]
    else:
        argv = []
    capsys.readouterr()
    code = spec_reviewer.main(argv)
    captured = capsys.readouterr()
    assert code == 2
    err_lines = captured.err.splitlines()
    assert err_lines, "nothing printed to stderr"
    assert err_lines[0].startswith("usage error: ")
    assert "Traceback" not in captured.err
    assert "Traceback" not in captured.out