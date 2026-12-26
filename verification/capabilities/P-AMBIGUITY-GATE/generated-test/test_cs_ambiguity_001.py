# hotdocs-criterion: sha256:c068e872095a5c5d0658ddc82e27ff301894d6b7a756424e9c96f8dc46ad505c
import importlib.util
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


def _build_clean_corpus(repo_root):
    specs = repo_root / "specs"
    _write(
        specs / "glossary.md",
        "# Glossary\n\n"
        "- **Widget** — a thing the foo component counts.\n",
    )
    comp = specs / "components" / "foo"
    _write(
        comp / "component.md",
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
        "Counts widgets.\n"
        "\n"
        "## Behavior\n"
        "\n"
        "- `R-FOO-001`: `foo()` returns 1.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n`foo()` MUST return `1`.\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the foo component\n"
        "When foo() is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nfoo() -> int\n```\n",
    )


def _submit_uncovered_requirement(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    component_md = comp / "component.md"
    text = component_md.read_text(encoding="utf-8")
    text = text + "- `R-FOO-002`: `foo()` never raises.\n"
    component_md.write_text(text, encoding="utf-8")
    _write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n`foo()` MUST NOT raise.\n",
    )


def test_cs_ambiguity_001_uncovered_requirement_blocks_merge(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_clean_corpus(repo_root)

    spec_linter = _load_spec_linter()

    # Precondition: the corpus is otherwise lint-clean.
    baseline = spec_linter.lint(None, repo_root)
    assert field(baseline, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(baseline, "findings")
    ]

    # The spec change: a Behavior requirement with no covering criterion.
    _submit_uncovered_requirement(repo_root)

    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))
    fail_findings = [f for f in findings if field(f, "severity") == "fail"]
    assert fail_findings, findings
    assert field(report, "hard_failures") >= 1

    relevant = [
        f
        for f in fail_findings
        if "R-FOO-002" in str(field(f, "file"))
        or "R-FOO-002" in str(field(f, "message"))
    ]
    assert relevant, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in fail_findings
    ]

    # The merge is blocked: the lint gate exits non-zero.
    exit_code = spec_linter.main(["--repo-root=" + str(repo_root)])
    assert exit_code == 1

    # Blocked before generation runs: nothing generated or verified.
    assert not (repo_root / "gen").exists()
    assert not (repo_root / "verification").exists()