# hotdocs-criterion: sha256:e59ff001285edf17e15ea0f8972d93f0d922934cdca484318733c314dfff09a2
import json
from pathlib import Path

import spec_completeness_assistant


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


WARN_FINDING = {
    "rule_id": "R-LINT-099",
    "severity": "warn",
    "file": "specs/components/foo/component.md",
    "line": 1,
    "message": "a warning for the test",
}


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Foo does a thing.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** — Foo MUST do a thing.\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given foo\n"
        "When it runs\n"
        "Then it does a thing\n"
        "```\n",
    )


def _write_stand_ins(repo_root, log_path):
    log = repr(str(log_path))
    header = (
        "import json\n"
        "\n"
        "LOG_PATH = " + log + "\n"
        "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
        "\n"
    )

    linter_src = (
        header
        + "WARN_FINDING = " + repr(WARN_FINDING) + "\n"
        "\n"
        "\n"
        "def lint(paths, repo_root, strict=False, judge=None):\n"
        "    _log({'call': 'lint', 'paths': repr(paths), 'repo_root': str(repo_root),\n"
        "          'strict': strict, 'judge': repr(judge), 'judge_is_none': judge is None})\n"
        "    return {\n"
        "        'findings': [dict(WARN_FINDING)],\n"
        "        'summary': {'hard_failures': 0, 'warnings': 1, 'skipped': 0},\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "spec-linter" / "spec_linter.py", linter_src)

    impact_src = (
        header
        + "def compute_blast_radius(changed_ids, repo_root):\n"
        "    _log({'call': 'compute_blast_radius', 'changed_ids': list(changed_ids),\n"
        "          'repo_root': str(repo_root)})\n"
        "    return {\n"
        "        'impacted': [\n"
        "            {'component_id': 'comp-foo', 'reason': 'direct', 'via': None},\n"
        "        ],\n"
        "        'precondition_error': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", impact_src)

    reviewer_src = (
        header
        + "class _Report:\n"
        "    def to_dict(self):\n"
        "        return {'findings': []}\n"
        "\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
        "          write_proposals=False, fresh=False):\n"
        "    _log({'call': 'check', 'targets': list(targets), 'repo_root': str(repo_root),\n"
        "          'model': model, 'llm_backend': repr(llm_backend),\n"
        "          'write_proposals': write_proposals, 'fresh': fresh})\n"
        "    return _Report()\n"
        "\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log({'call': 'glossary_judge', 'model': model,\n"
        "          'llm_backend': repr(llm_backend)})\n"
        "\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "\n"
        "    return judge\n"
    )
    _write(repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py", reviewer_src)

    endpoint_src = (
        header
        + "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'call': 'complete', 'model': model, 'backend': repr(backend)})\n"
        "    return {\n"
        "        'text': None,\n"
        "        'model': model,\n"
        "        'backend': 'stand-in',\n"
        "        'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)


def _read_log(log_path):
    if not log_path.exists():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_ac_assist_007_no_model_runs_degraded_without_model_calls(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"

    _build_corpus(repo_root)
    _write_stand_ins(repo_root, log_path)

    report = spec_completeness_assistant.assist(["R-FOO-001"], repo_root)

    # lint_findings holds the warn finding
    findings = list(field(report, "lint_findings"))
    assert len(findings) == 1
    finding = findings[0]
    for key, expected in WARN_FINDING.items():
        assert field(finding, key) == expected

    # predicted_blast_radius is ["comp-foo"]
    assert list(field(report, "predicted_blast_radius")) == ["comp-foo"]

    # criterion_reviews has a comp-foo entry
    reviews = field(report, "criterion_reviews")
    assert "comp-foo" in reviews

    # degraded, completeness skipped, redundancy empty
    assert field(report, "degraded") is True
    assert field(report, "completeness_score") is None
    assert field(report, "completeness_rationale") is None
    assert list(field(report, "redundancy_flags")) == []

    entries = _read_log(log_path)
    calls = [e["call"] for e in entries]

    # lint was called with judge None
    lint_calls = [e for e in entries if e["call"] == "lint"]
    assert len(lint_calls) >= 1
    for e in lint_calls:
        assert e["judge_is_none"] is True
        assert e["judge"] == "None"

    # no complete and no glossary_judge call
    assert "complete" not in calls
    assert "glossary_judge" not in calls