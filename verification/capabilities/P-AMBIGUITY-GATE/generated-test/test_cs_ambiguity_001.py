# hotdocs-criterion: sha256:bd4f4b0f2edd7e86d9c62a3db89fa6051bd5b638dc182dc8e941da239e908390
"""CS-AMBIGUITY-001 (covers P-AMBIGUITY-GATE).

Given a component spec whose Behavior section contains a requirement with no
covering acceptance criterion, the corpus otherwise lint-clean,
When the spec change is submitted to the pipeline,
Then spec-linter reports a fail-severity finding and the merge is blocked
before generation runs.
"""

import importlib.util
import sys
from pathlib import Path

import capability_scenario_verifier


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
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _component_md(requirement_ids):
    behavior_lines = ""
    for rid in requirement_ids:
        behavior_lines = behavior_lines + "- " + rid + "\n"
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
        "Foo greets callers.\n"
        "\n"
        "## Behavior\n"
        "\n"
        + behavior_lines
    )


def _requirement(rid, sentence):
    return "# " + rid + "\n\n" + sentence + "\n"


def _acceptance(aid, rid):
    return (
        "# " + aid + "\n"
        "\n"
        "Covers: " + rid + "\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given a caller\n"
        "When the caller asks foo for a greeting\n"
        "Then foo returns a greeting\n"
        "```\n"
    )


def _build_clean_corpus(repo_root):
    specs = repo_root / "specs"
    _write(
        specs / "glossary.md",
        "# Glossary\n\n- **Greeting** — a short welcome message.\n",
    )
    comp = specs / "components" / "foo"
    _write(comp / "component.md", _component_md(["R-FOO-001"]))
    _write(
        comp / "requirements" / "R-FOO-001.md",
        _requirement("R-FOO-001", "Foo MUST return a greeting when asked."),
    )
    _write(comp / "acceptance" / "AC-FOO-001.md", _acceptance("AC-FOO-001", "R-FOO-001"))


def _add_uncovered_requirement(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    _write(comp / "component.md", _component_md(["R-FOO-001", "R-FOO-002"]))
    _write(
        comp / "requirements" / "R-FOO-002.md",
        _requirement("R-FOO-002", "Foo MUST greet in the caller's language."),
    )


def _snapshot(repo_root):
    return sorted(
        str(p.relative_to(repo_root)) for p in repo_root.rglob("*") if p.is_file()
    )


def test_uncovered_requirement_fails_lint_and_blocks_merge_before_generation(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    spec_linter = _load_spec_linter()

    # Precondition: the corpus is otherwise lint-clean, and every requirement
    # file's first "# " heading is exactly its own id.
    _build_clean_corpus(repo_root)
    for req in (repo_root / "specs" / "components" / "foo" / "requirements").glob("*.md"):
        first_heading = next(
            line for line in req.read_text(encoding="utf-8").splitlines()
            if line.startswith("# ")
        )
        assert first_heading == "# " + req.stem
    clean_report = spec_linter.lint(None, repo_root)
    assert field(clean_report, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(clean_report, "findings")
    ]

    # The spec change: a Behavior-listed requirement with no covering criterion.
    _add_uncovered_requirement(repo_root)
    req_file = repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-002.md"
    assert req_file.read_text(encoding="utf-8").splitlines()[0] == "# R-FOO-002"

    before_files = _snapshot(repo_root)

    # Submitted to the pipeline: spec-linter runs as the merge gate.
    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))
    fail_findings = [f for f in findings if field(f, "severity") == "fail"]

    assert field(report, "hard_failures") >= 1
    assert fail_findings, findings
    assert any(
        "R-FOO-002" in str(field(f, "file")) or "R-FOO-002" in str(field(f, "message"))
        for f in fail_findings
    ), [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in fail_findings
    ]

    # The merge is blocked: the lint gate exits 1 on a fail-severity finding.
    exit_code = spec_linter.main(["--repo-root=" + str(repo_root)])
    assert exit_code == 1

    # ...before generation runs: the gate produced no generated or
    # verification artifacts and changed nothing in the repository.
    assert not (repo_root / "gen").exists()
    assert not (repo_root / "verification").exists()
    assert _snapshot(repo_root) == before_files