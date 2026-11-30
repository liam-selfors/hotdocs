# hotdocs-criterion: sha256:a5e89a866334f100c8528a7880fa36bb8ea953b6646cfd0fa9898021125ea0d5
"""CS-AMBIGUITY-001 (covers P-AMBIGUITY-GATE).

Given a component spec whose Behavior section contains a requirement with no
covering acceptance criterion, the corpus otherwise lint-clean,
When the spec change is submitted to the pipeline,
Then spec-linter reports a fail-severity finding and the merge is blocked
before generation runs.
"""

import importlib.util
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _load_spec_linter():
    gen = next(
        p
        for p in Path(capability_scenario_verifier.__file__).resolve().parents
        if p.name == "gen"
    )
    base = gen / "spec-linter"
    path = (
        base / "spec_linter.py"
        if (base / "spec_linter.py").is_file()
        else base / "spec_linter" / "__init__.py"
    )
    return load_module(path, "spec_linter")


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _requirement(req_id, sentence):
    return "# " + req_id + "\n\n" + sentence + "\n"


def _criterion(ac_id, req_id, then_line):
    return (
        "# " + ac_id + "\n"
        + "\n"
        + "Covers: " + req_id + "\n"
        + "Kind: generated-test\n"
        + "\n"
        + "```gherkin\n"
        + "Given an integer 3\n"
        + "When foo is called with it\n"
        + "Then " + then_line + "\n"
        + "```\n"
    )


def _build_corpus(repo_root):
    specs = repo_root / "specs"
    comp = specs / "components" / "foo"

    _write(
        specs / "glossary.md",
        "# Glossary\n\n"
        "Canonical vocabulary for this spec corpus.\n\n"
        "- **Widget** — a thing foo returns.\n",
    )

    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [team-a]\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "depends_on: []\n"
        "realizes: []\n"
        "uses_var: []\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo returns integers it is given, unchanged or doubled.\n"
        "\n"
        "## Behavior\n"
        "\n"
        "- `R-FOO-001` — `foo(x)` returns `x`.\n"
        "- `R-FOO-002` — `double(x)` returns twice `x`.\n",
    )

    _write(
        comp / "requirements" / "R-FOO-001.md",
        _requirement("R-FOO-001", "`foo(x)` MUST return `x` unchanged."),
    )
    _write(
        comp / "requirements" / "R-FOO-002.md",
        _requirement("R-FOO-002", "`double(x)` MUST return `2 * x`."),
    )

    _write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nfoo(x: int) -> int\ndouble(x: int) -> int\n```\n",
    )

    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        _criterion("AC-FOO-001", "R-FOO-001", "the result is 3"),
    )
    _write(
        comp / "acceptance" / "AC-FOO-002.md",
        _criterion("AC-FOO-002", "R-FOO-002", "the result is 6"),
    )
    return comp


def _snapshot(repo_root):
    return sorted(
        str(p.relative_to(repo_root)) for p in repo_root.rglob("*") if p.is_file()
    )


def _mentions(finding, needle):
    return needle in str(field(finding, "message")) or needle in str(
        field(finding, "file")
    )


def test_uncovered_requirement_fails_lint_and_blocks_merge(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    comp = _build_corpus(repo_root)
    spec_linter = _load_spec_linter()

    # Precondition: with every requirement covered, the corpus is lint-clean.
    baseline = spec_linter.lint(None, repo_root)
    assert field(baseline, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(baseline, "findings")
        if field(f, "severity") == "fail"
    ]

    # The spec change: R-FOO-002 stays in Behavior, its covering criterion goes.
    (comp / "acceptance" / "AC-FOO-002.md").unlink()
    before = _snapshot(repo_root)

    report = spec_linter.lint(None, repo_root)

    # Then: spec-linter reports a fail-severity finding ...
    fails = [f for f in field(report, "findings") if field(f, "severity") == "fail"]
    assert field(report, "hard_failures") >= 1
    assert fails, "expected at least one fail-severity finding"
    assert any(_mentions(f, "R-FOO-002") for f in fails), [
        (field(f, "rule_id"), field(f, "file"), field(f, "message")) for f in fails
    ]
    # ... about the uncovered requirement only: R-FOO-001 is still covered.
    assert not any(
        _mentions(f, "R-FOO-001") and not _mentions(f, "R-FOO-002") for f in fails
    )

    # ... and the merge is blocked: the lint gate exits with code 1.
    capsys.readouterr()
    code = spec_linter.main(["--format=json", "--repo-root=" + str(repo_root)])
    assert code == 1
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert any(
        f["severity"] == "fail" and ("R-FOO-002" in f["message"] or "R-FOO-002" in f["file"])
        for f in payload["findings"]
    )

    # ... before generation runs: the gate produced no generated code or
    # verification artifacts, and changed nothing in the repository.
    assert not (repo_root / "gen").exists()
    assert not (repo_root / "verification").exists()
    assert _snapshot(repo_root) == before