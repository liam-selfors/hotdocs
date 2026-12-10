# hotdocs-criterion: sha256:3dc8777c6c7ba09dac745d4d68051d94a777718b57487ee9dbdc9aaea64ac72f
import json
from pathlib import Path

import spec_completeness_assistant


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_helper(log_path):
    return (
        "import json\n"
        "LOG_PATH = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(record):\n"
        "    with open(LOG_PATH, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(record) + '\\n')\n"
        "\n"
    )


def _write_corpus(repo_root):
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
        "**R-FOO-001** \u2014 `foo` MUST return 1.\n",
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
        "When foo runs\n"
        "Then it returns 1\n"
        "```\n",
    )


def _write_fakes(repo_root, log_path):
    helper = _log_helper(log_path)

    linter_src = (
        helper
        + "def lint(paths, repo_root, strict=False, judge=None):\n"
        "    _log({'fn': 'lint', 'paths': None if paths is None else [str(p) for p in paths],\n"
        "          'repo_root': str(repo_root), 'strict': strict,\n"
        "          'judge': None if judge is None else 'callable'})\n"
        "    return {'findings': [],\n"
        "            'summary': {'hard_failures': 0, 'warnings': 0, 'skipped': 0}}\n"
    )
    _write(repo_root / "gen" / "spec-linter" / "spec_linter.py", linter_src)

    impact_src = (
        helper
        + "def compute_blast_radius(changed_ids, repo_root):\n"
        "    _log({'fn': 'compute_blast_radius', 'changed_ids': list(changed_ids),\n"
        "          'repo_root': str(repo_root)})\n"
        "    return {\n"
        "        'impacted': [\n"
        "            {'component_id': 'comp-foo', 'reason': 'direct', 'via': None},\n"
        "            {'component_id': 'comp-bar', 'reason': 'transitive-interface',\n"
        "             'via': 'comp-foo'},\n"
        "        ],\n"
        "        'precondition_error': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", impact_src)

    reviewer_src = (
        helper
        + "class _Report:\n"
        "    def __init__(self, target):\n"
        "        self.target = target\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'findings': [], 'target': self.target}\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
        "          write_proposals=False, fresh=False):\n"
        "    _log({'fn': 'check', 'targets': list(targets), 'repo_root': str(repo_root),\n"
        "          'model': model, 'write_proposals': write_proposals,\n"
        "          'fresh': fresh})\n"
        "    if targets[0] == 'comp-bar':\n"
        "        raise RuntimeError('boom')\n"
        "    return _Report(targets[0])\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log({'fn': 'glossary_judge', 'model': model})\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
    )
    _write(repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py", reviewer_src)

    endpoint_src = (
        helper
        + "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'fn': 'complete', 'model': model})\n"
        "    if 'redundancy' in prompt.lower() and 'completeness_score' not in prompt:\n"
        "        text = json.dumps({'redundancy_flags': []})\n"
        "    else:\n"
        "        text = json.dumps({'completeness_score': 0.5,\n"
        "                           'completeness_rationale': 'ok'})\n"
        "    return {'text': text, 'model': model, 'backend': 'fake',\n"
        "            'model_call_error': None}\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)


def _setup(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_corpus(repo_root)
    _write_fakes(repo_root, log_path)
    return repo_root, log_path


def _read_log(log_path):
    if not log_path.is_file():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_criterion_reviews_with_model(tmp_path):
    repo_root, log_path = _setup(tmp_path)

    report = spec_completeness_assistant.assist(
        ["R-FOO-001"], repo_root, model="fake-model"
    )

    reviews = field(report, "criterion_reviews")
    assert reviews == {
        "comp-foo": {"findings": [], "target": "comp-foo"},
        "comp-bar": {"error": "boom"},
    }

    calls = _read_log(log_path)
    checks = [c for c in calls if c["fn"] == "check"]
    assert [c["targets"] for c in checks] == [["comp-foo"], ["comp-bar"]]
    for c in checks:
        assert c["model"] is None
        assert c["write_proposals"] is False


def test_criterion_reviews_without_model(tmp_path):
    repo_root, log_path = _setup(tmp_path)

    report = spec_completeness_assistant.assist(["R-FOO-001"], repo_root)

    reviews = field(report, "criterion_reviews")
    assert set(reviews.keys()) == {"comp-foo", "comp-bar"}

    calls = _read_log(log_path)
    assert [c for c in calls if c["fn"] == "complete"] == []
    checks = [c for c in calls if c["fn"] == "check"]
    assert [c["targets"] for c in checks] == [["comp-foo"], ["comp-bar"]]