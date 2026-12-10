# hotdocs-criterion: sha256:4b9026054ed16adf5ececc632a85d3ac589103257379c87b63ab2c75655dbd2f
import importlib.util
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_module(path, module_name):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def load_spec_linter():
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


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def component_md(requirement_ids):
    behavior_lines = "".join(
        "- `" + rid + "`: foo behaves as that requirement states.\n"
        for rid in requirement_ids
    )
    return (
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: []\n"
        "uses_var: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo doubles an integer.\n"
        "\n"
        "## Behavior\n"
        "\n"
        + behavior_lines
    )


def build_clean_corpus(repo_root):
    specs = repo_root / "specs"
    write(
        specs / "glossary.md",
        "# Glossary\n\nCanonical vocabulary for this corpus.\n",
    )
    comp = specs / "components" / "foo"
    write(comp / "component.md", component_md(["R-FOO-001"]))
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n`foo(x)` MUST return twice `x`.\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given an integer 2\n"
        "When foo is called with it\n"
        "Then the result is 4\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nfoo(x: int) -> int\n```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")


def submit_uncovered_requirement(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    write(comp / "component.md", component_md(["R-FOO-001", "R-FOO-002"]))
    write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n`foo(x)` MUST raise `ValueError` for a negative `x`.\n",
    )


def test_cs_ambiguity_001_uncovered_requirement_blocks_merge(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    spec_linter = load_spec_linter()

    # The corpus is otherwise lint-clean before the change.
    build_clean_corpus(repo_root)
    baseline = spec_linter.lint(None, repo_root)
    assert field(baseline, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(baseline, "findings")
    ]

    # The spec change: a Behavior requirement with no covering criterion.
    submit_uncovered_requirement(repo_root)

    report = spec_linter.lint(None, repo_root)
    findings = field(report, "findings")
    fail_findings = [f for f in findings if field(f, "severity") == "fail"]
    assert fail_findings, "expected a fail-severity finding for the uncovered requirement"
    assert field(report, "hard_failures") >= 1
    assert any(
        "R-FOO-002" in str(field(f, "message")) or "R-FOO-002" in str(field(f, "file"))
        for f in fail_findings
    ), [(field(f, "rule_id"), field(f, "file"), field(f, "message")) for f in fail_findings]

    # The pipeline's lint gate blocks the merge: non-zero exit for a fail finding.
    capsys.readouterr()
    exit_code = spec_linter.main(["--format=json", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert exit_code == 1
    parsed = json.loads(out)
    assert any(f["severity"] == "fail" for f in parsed["findings"])
    assert parsed["summary"]["hard_failures"] >= 1

    # Blocked before generation runs: nothing was generated for the component.
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()