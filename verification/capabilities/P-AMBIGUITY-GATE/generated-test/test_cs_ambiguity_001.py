# hotdocs-criterion: sha256:a8e1f42cd75e30f195921e583d7760d6fef2c674fe33b892d475cafe42052afb
"""CS-AMBIGUITY-001: a requirement with no covering acceptance criterion is a
fail-severity spec-linter finding, and the merge is blocked before generation
runs."""

import importlib.util
import json
import sys
from pathlib import Path

import capability_scenario_verifier
import spec_completeness_assistant


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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
    spec = importlib.util.spec_from_file_location("spec_linter", path)
    spec_linter = importlib.util.module_from_spec(spec)
    sys.modules["spec_linter"] = spec_linter
    spec.loader.exec_module(spec_linter)
    return spec_linter


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_corpus(repo_root):
    specs = repo_root / "specs"
    write(
        specs / "glossary.md",
        "# Glossary\n\n- **Foo value** — the number foo returns.\n",
    )
    comp = specs / "components" / "foo"
    write(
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
        "Foo returns a fixed number.\n"
        "\n"
        "## Behavior\n"
        "\n"
        "- R-FOO-001: foo returns 1.\n",
    )
    write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n`foo()` MUST return `1`.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nfoo() -> int\n```\n",
    )
    write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given the foo library\n"
        "When foo is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    write(repo_root / "legacy" / "foo" / "foo.py", "def foo():\n    return 1\n")
    return comp


def write_fakes(repo_root, log_path):
    gen = repo_root / "gen"
    log = repr(str(log_path))
    header = (
        "def _log(line):\n"
        "    with open(" + log + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(line + '\\n')\n"
        "\n"
    )
    write(
        gen / "impact-analyzer" / "impact_analyzer.py",
        header
        + "def compute_blast_radius(changed_ids, repo_root):\n"
        "    _log('impact_analyzer.compute_blast_radius')\n"
        "    return {'impacted': [{'component_id': 'comp-foo'}], "
        "'precondition_error': None}\n",
    )
    write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        header
        + "class _Report:\n"
        "    def to_dict(self):\n"
        "        return {'targets': [], 'criteria_checked': [], 'findings': [],\n"
        "                'gaps': [], 'writable': {}, 'lint_findings': [],\n"
        "                'proposals': [], 'cached': [], 'degraded': True}\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, "
        "write_proposals=False):\n"
        "    _log('spec_reviewer.check')\n"
        "    return _Report()\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log('spec_reviewer.glossary_judge')\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return (False, 'no conflict')\n"
        "    return judge\n",
    )
    write(
        gen / "llm-endpoint" / "llm_endpoint.py",
        header
        + "def complete(prompt, model, backend=None, **params):\n"
        "    _log('llm_endpoint.complete')\n"
        "    return {'text': '{}', 'model': model, 'backend': 'mock', "
        "'model_call_error': None}\n",
    )


def fail_findings_for_requirement(findings):
    out = []
    for f in findings:
        if field(f, "severity") != "fail":
            continue
        text = str(field(f, "file")) + " " + str(field(f, "message"))
        if "R-FOO-001" in text:
            out.append(f)
    return out


def test_uncovered_requirement_fails_lint_and_blocks_merge(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    comp = build_corpus(repo_root)

    spec_linter = load_spec_linter()

    # The corpus, with the requirement covered, is lint-clean.
    assert spec_linter.lint(None, repo_root).hard_failures == 0

    # Remove the only covering criterion: the requirement is now uncovered.
    (comp / "acceptance" / "AC-FOO-001.md").unlink()

    report = spec_linter.lint(None, repo_root)
    assert field(report, "hard_failures") >= 1
    findings = list(field(report, "findings"))
    assert fail_findings_for_requirement(findings), findings

    # The lint gate blocks: exit code 1 with a fail-severity finding.
    capsys.readouterr()
    code = spec_linter.main(["--repo-root=" + str(repo_root), "--format=json"])
    out = capsys.readouterr().out
    assert code == 1
    doc = json.loads(out)
    assert any(f["severity"] == "fail" for f in doc["findings"])
    assert fail_findings_for_requirement(doc["findings"])

    # Submitting the change halts the pipeline at lint, before anything past
    # it (blast radius, review, model calls, generation) runs.
    log_path = tmp_path / "calls.log"
    write_fakes(repo_root, log_path)

    result = spec_completeness_assistant.assist(["comp-foo"], repo_root)
    assert field(result, "halted") is True
    assert fail_findings_for_requirement(list(field(result, "lint_findings")))

    exit_code = spec_completeness_assistant.main(
        ["--changed=comp-foo", "--repo-root=" + str(repo_root)]
    )
    assert exit_code == 1

    calls = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert "impact_analyzer.compute_blast_radius" not in calls
    assert "spec_reviewer.check" not in calls
    assert "llm_endpoint.complete" not in calls

    # No generation output or verification artifacts were produced.
    assert not (repo_root / "gen" / "foo").exists()
    assert not (repo_root / "verification" / "foo").exists()