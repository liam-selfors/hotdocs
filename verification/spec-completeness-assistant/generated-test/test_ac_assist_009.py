# hotdocs-criterion: sha256:6d97d22a952e9508fd1232fc071e6a6caec9349b7e6750370e7267ef43ecfaff
import json
from pathlib import Path

import pytest

import spec_completeness_assistant


WARN_RULE_ID = "R-LINT-010"
FAIL_RULE_ID = "R-LINT-003"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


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
        "A fixture component.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** \u2014 `foo()` MUST return 1.\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given nothing\n"
        "When foo() runs\n"
        "Then it returns 1\n"
        "```\n",
    )


def _build_stand_ins(repo_root, severity, rule_id, finding_file, completeness_text, log_path):
    gen = repo_root / "gen"

    lint_src = (
        "def lint(paths, repo_root, strict=False, judge=None):\n"
        "    finding = {'rule_id': " + repr(rule_id) + ", 'severity': " + repr(severity)
        + ", 'file': " + repr(finding_file) + ", 'line': 1, 'message': "
        + repr("stand-in finding") + "}\n"
        "    hard = 1 if finding['severity'] == 'fail' else 0\n"
        "    warns = 1 if finding['severity'] == 'warn' else 0\n"
        "    return {'findings': [finding], 'summary': {'hard_failures': hard, "
        "'warnings': warns, 'skipped': 0}}\n"
    )
    _write(gen / "spec-linter" / "spec_linter.py", lint_src)

    impact_src = (
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    return {'impacted': [{'component_id': 'comp-foo', 'reason': 'direct', "
        "'via': None}], 'precondition_error': None}\n"
    )
    _write(gen / "impact-analyzer" / "impact_analyzer.py", impact_src)

    reviewer_src = (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'findings': []}\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False,\n"
        "          fresh=False):\n"
        "    return _Report()\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
    )
    _write(gen / "spec-reviewer" / "spec_reviewer.py", reviewer_src)

    endpoint_src = (
        "import json as _json\n"
        "\n"
        "def complete(prompt, model, *, backend=None, **params):\n"
        "    with open(" + repr(str(log_path)) + ", 'a', encoding='utf-8') as fh:\n"
        "        fh.write(_json.dumps({'model': model}) + '\\n')\n"
        "    return {'text': " + repr(completeness_text) + ", 'model': model, "
        "'backend': 'fake', 'model_call_error': None}\n"
    )
    _write(gen / "llm-endpoint" / "llm_endpoint.py", endpoint_src)


COMPLETENESS_TEXT = json.dumps(
    {"completeness_score": 0.7, "completeness_rationale": "AC missing"}
)


@pytest.fixture
def warn_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_corpus(repo_root)
    log_path = tmp_path / "complete_calls.log"
    _build_stand_ins(
        repo_root,
        "warn",
        WARN_RULE_ID,
        "specs/components/foo/component.md",
        COMPLETENESS_TEXT,
        log_path,
    )
    return repo_root, log_path


@pytest.fixture
def fail_repo(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_corpus(repo_root)
    log_path = tmp_path / "complete_calls.log"
    _build_stand_ins(
        repo_root,
        "fail",
        FAIL_RULE_ID,
        "specs/components/foo/component.md",
        COMPLETENESS_TEXT,
        log_path,
    )
    return repo_root, log_path


def test_json_degraded_output(warn_repo, capsys):
    repo_root, _ = warn_repo
    code = spec_completeness_assistant.main(
        ["--changed=R-FOO-001", "--repo-root=" + str(repo_root), "--format=json"]
    )
    out = capsys.readouterr().out
    assert code == 0
    data = json.loads(out)
    assert data["predicted_blast_radius"] == ["comp-foo"]
    assert data["degraded"] is True


def test_text_output_with_space_separated_flags(warn_repo, capsys):
    repo_root, _ = warn_repo
    code = spec_completeness_assistant.main(
        ["--changed", "R-FOO-001", "--repo-root", str(repo_root), "--format", "text"]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert WARN_RULE_ID in out
    assert "comp-foo" in out


def test_model_json_output(warn_repo, capsys):
    repo_root, log_path = warn_repo
    code = spec_completeness_assistant.main(
        [
            "--changed=R-FOO-001",
            "--repo-root=" + str(repo_root),
            "--model=fake-model",
            "--format=json",
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert log_path.is_file()
    calls = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert calls
    assert all(c["model"] == "fake-model" for c in calls)
    data = json.loads(out)
    assert data["degraded"] is False
    assert data["completeness_score"] == 0.7


def test_model_text_output(warn_repo, capsys):
    repo_root, _ = warn_repo
    code = spec_completeness_assistant.main(
        [
            "--changed=R-FOO-001",
            "--repo-root=" + str(repo_root),
            "--model=fake-model",
            "--format=text",
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "0.7" in out


def test_halt_returns_1(fail_repo, capsys):
    repo_root, _ = fail_repo
    assert (repo_root / "specs" / "components" / "foo" / "requirements" / "R-FOO-001.md").is_file()
    code = spec_completeness_assistant.main(
        ["--changed=R-FOO-001", "--repo-root=" + str(repo_root)]
    )
    capsys.readouterr()
    assert code == 1


@pytest.mark.parametrize(
    "argv_builder",
    [
        lambda root: [],
        lambda root: ["serve", "--changed=R-FOO-001"],
        lambda root: ["--repo-root=" + root],
        lambda root: ["--changed=R-FOO-001", "--repo-root=" + root, "--format=bogus"],
        lambda root: ["--changed=R-FOO-001", "--repo-root=" + root, "--hotdocs-smoke-unknown"],
        lambda root: ["--repo-root=" + root, "--changed"],
    ],
    ids=[
        "empty",
        "stray-word",
        "no-changed",
        "bogus-format",
        "unknown-argument",
        "changed-last-no-value",
    ],
)
def test_usage_errors_return_2(warn_repo, capsys, argv_builder):
    repo_root, _ = warn_repo
    code = spec_completeness_assistant.main(argv_builder(str(repo_root)))
    capsys.readouterr()
    assert code == 2