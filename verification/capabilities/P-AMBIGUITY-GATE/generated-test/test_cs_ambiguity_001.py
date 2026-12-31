# hotdocs-criterion: sha256:c15c58b1bc1f8936b94b649d3cfb2bb60cc23be11bd05209143333f630a1bff2
import importlib.util
import json
import sys
from pathlib import Path

import capability_scenario_verifier


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def load_spec_linter():
    gen = next(p for p in Path(capability_scenario_verifier.__file__).resolve().parents if p.name == "gen")
    base = gen / "spec-linter"
    path = base / "spec_linter.py" if (base / "spec_linter.py").is_file() else base / "spec_linter" / "__init__.py"
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


COMPONENT_MD = (
    "---\n"
    "id: comp-foo\n"
    "title: Foo\n"
    "status: draft\n"
    "owners: [pipeline-team]\n"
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
    "Foo returns a greeting.\n"
    "\n"
    "## Behavior\n"
    "\n"
    "- R-FOO-001: foo returns a greeting.\n"
)

REQUIREMENT_MD = (
    "# R-FOO-001\n"
    "\n"
    "`greet()` MUST return the string `hello`.\n"
)

ACCEPTANCE_MD = (
    "# AC-FOO-001\n"
    "\n"
    "Covers: R-FOO-001\n"
    "Kind: generated-test\n"
    "\n"
    "```gherkin\n"
    "Given the foo component\n"
    "When greet is called\n"
    "Then it returns hello\n"
    "```\n"
)

LIBRARY_MD = (
    "# Library\n"
    "\n"
    "```\n"
    "greet() -> str\n"
    "```\n"
)

GLOSSARY_MD = (
    "# Glossary\n"
    "\n"
    "- **Greeting** — the string a greeter returns.\n"
)


def build_corpus(repo_root, with_acceptance):
    comp = repo_root / "specs" / "components" / "foo"
    write(repo_root / "specs" / "glossary.md", GLOSSARY_MD)
    write(comp / "component.md", COMPONENT_MD)
    write(comp / "requirements" / "R-FOO-001.md", REQUIREMENT_MD)
    write(comp / "interface" / "library.md", LIBRARY_MD)
    if with_acceptance:
        write(comp / "acceptance" / "AC-FOO-001.md", ACCEPTANCE_MD)


def test_cs_ambiguity_001_uncovered_requirement_blocks_merge(tmp_path, capsys):
    spec_linter = load_spec_linter()

    # Baseline: the same corpus with the requirement covered is lint-clean.
    clean_root = tmp_path / "clean"
    build_corpus(clean_root, with_acceptance=True)
    clean_report = spec_linter.lint(None, clean_root)
    assert field(clean_report, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(clean_report, "findings")
    ]
    assert spec_linter.main(["--repo-root=" + str(clean_root)]) == 0
    capsys.readouterr()

    # The spec change: a requirement with no covering acceptance criterion.
    repo_root = tmp_path / "repo"
    build_corpus(repo_root, with_acceptance=False)

    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))
    fail_findings = [f for f in findings if field(f, "severity") == "fail"]
    assert fail_findings, "expected a fail-severity finding for the uncovered requirement"
    assert field(report, "hard_failures") >= 1
    assert any(
        "R-FOO-001" in str(field(f, "message")) or "R-FOO-001" in str(field(f, "file"))
        for f in fail_findings
    ), [(field(f, "rule_id"), field(f, "file"), field(f, "message")) for f in fail_findings]

    # The pipeline's lint gate blocks the merge: exit code 1.
    code = spec_linter.main(["--format=json", "--repo-root=" + str(repo_root)])
    out = capsys.readouterr().out
    assert code == 1
    parsed = json.loads(out)
    assert parsed["summary"]["hard_failures"] >= 1
    assert any(f["severity"] == "fail" for f in parsed["findings"])

    # Blocked before generation runs: linting produced no generated output.
    assert not (repo_root / "gen").exists()
    assert not (repo_root / "verification").exists()