# hotdocs-criterion: sha256:5f83302d8755e13da2e660be7e813f7a968d14b288511a28e98ac30dc8b89db7
"""CS-AMBIGUITY-001 (covers P-AMBIGUITY-GATE).

Given a component spec whose Behavior section contains a requirement with no
covering acceptance criterion, the corpus otherwise lint-clean,
When the spec change is submitted to the pipeline,
Then spec-linter reports a fail-severity finding and the merge is blocked
before generation runs.
"""

from pathlib import Path

import spec_linter
import spec_completeness_assistant


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


COMPONENT_HEAD = (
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
    "Foo returns a small fixed number for its callers.\n"
    "\n"
    "## Behavior\n"
    "\n"
    "- R-FOO-001 — `foo()` returns `1`.\n"
)


def _build_clean_corpus(repo_root):
    specs = repo_root / "specs"
    _write(specs / "glossary.md", "# Glossary\n\nCanonical vocabulary for this fixture corpus.\n")
    comp = specs / "components" / "foo"
    _write(comp / "component.md", COMPONENT_HEAD)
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
        "When foo is called\n"
        "Then it returns 1\n"
        "```\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nfoo() -> int\n```\n\n`foo` returns an integer.\n",
    )
    return comp


def _submit_uncovered_requirement(comp):
    # The spec change: a new Behavior requirement with no covering criterion.
    _write(
        comp / "component.md",
        COMPONENT_HEAD + "- R-FOO-002 — `foo()` never raises.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n`foo()` MUST never raise.\n",
    )


def _write_downstream_fakes(repo_root, log_path):
    # Stand-ins for the steps that come after lint; each logs every call so
    # the test can confirm none of them ran once lint blocked the change.
    ia = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('impact_analyzer.compute_blast_radius\\n')\n"
        "    return {'impacted': [{'component_id': 'comp-foo'}], 'precondition_error': None}\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", ia)

    sr = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "class _Report:\n"
        "    def to_dict(self):\n"
        "        return {'targets': [], 'criteria_checked': [], 'findings': [], 'gaps': [],\n"
        "                'writable': {}, 'lint_findings': [], 'proposals': [], 'cached': [],\n"
        "                'degraded': True}\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('spec_reviewer.check\\n')\n"
        "    return _Report()\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('spec_reviewer.glossary_judge\\n')\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
    )
    _write(repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py", sr)

    le = (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def complete(prompt, model, backend=None, **params):\n"
        "    with open(LOG, 'a') as fh:\n"
        "        fh.write('llm_endpoint.complete\\n')\n"
        "    return {'text': '{}', 'model': model, 'backend': 'mock', 'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", le)


def test_cs_ambiguity_001_uncovered_requirement_blocks_merge(tmp_path, capsys):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    comp = _build_clean_corpus(repo_root)

    # Precondition: the corpus is lint-clean before the change.
    baseline = spec_linter.lint(None, repo_root)
    assert field(baseline, "hard_failures") == 0, [
        (field(f, "rule_id"), field(f, "file"), field(f, "message"))
        for f in field(baseline, "findings")
    ]

    # The spec change: a requirement in Behavior with no covering criterion.
    _submit_uncovered_requirement(comp)

    # Then spec-linter reports a fail-severity finding for it.
    report = spec_linter.lint(None, repo_root)
    findings = list(field(report, "findings"))
    fails = [f for f in findings if field(f, "severity") == "fail"]
    assert fails, "expected a fail-severity finding for the uncovered requirement"
    assert field(report, "hard_failures") >= 1
    assert any(
        "R-FOO-002" in str(field(f, "message")) or "R-FOO-002" in str(field(f, "file"))
        for f in fails
    ), [(field(f, "rule_id"), field(f, "file"), field(f, "message")) for f in fails]

    # The lint gate blocks the merge: non-zero exit for a fail finding.
    exit_code = spec_linter.main(["--repo-root=" + str(repo_root)])
    capsys.readouterr()
    assert exit_code == 1

    # And it blocks before generation runs: the pipeline halts at lint and
    # never proceeds to blast-radius computation, review or any model call.
    log_path = tmp_path / "calls.log"
    log_path.write_text("", encoding="utf-8")
    _write_downstream_fakes(repo_root, log_path)

    assisted = spec_completeness_assistant.assist(["R-FOO-002"], repo_root)
    assert field(assisted, "halted") is True
    lint_findings = list(field(assisted, "lint_findings"))
    assert any(field(f, "severity") == "fail" for f in lint_findings)
    assert list(field(assisted, "predicted_blast_radius")) == []

    calls = [line for line in log_path.read_text(encoding="utf-8").splitlines() if line]
    assert calls == [], calls