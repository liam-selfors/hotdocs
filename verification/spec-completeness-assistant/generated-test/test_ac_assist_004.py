# hotdocs-criterion: sha256:80d8cb154b1576bc7e042c14445fe97daf761c4794b3d8915dd8630aaf95e2a2
import json
from pathlib import Path

import spec_completeness_assistant


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_corpus(repo_root):
    comp = repo_root / "specs" / "components" / "foo"
    _write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Foo** \u2014 the example component.\n",
    )
    _write(
        comp / "component.md",
        "---\n"
        "id: comp-foo\n"
        "title: Foo\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "sealed: true\n"
        "source_path: legacy/foo/\n"
        "---\n"
        "\n"
        "# Foo\n"
        "\n"
        "Doubles numbers.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n\n**R-FOO-001** \u2014 `foo(x)` MUST return 2 * x.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-002.md",
        "# R-FOO-002\n\n**R-FOO-002** \u2014 `foo(x)` MUST raise `ValueError` for a negative `x`.\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given x is 2\n"
        "When foo(x) runs\n"
        "Then it returns 4\n"
        "```\n",
    )
    _write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nfoo(x: int) -> int\n```\n",
    )


def _write_stand_ins(repo_root, log_path, completeness_text):
    gen = repo_root / "gen"

    _write(
        gen / "spec-linter" / "spec_linter.py",
        "def lint(paths, repo_root, strict=False, judge=None):\n"
        "    return {\n"
        "        'findings': [],\n"
        "        'summary': {'hard_failures': 0, 'warnings': 0, 'skipped': 0},\n"
        "    }\n",
    )

    _write(
        gen / "impact-analyzer" / "impact_analyzer.py",
        "def compute_blast_radius(changed_ids, repo_root):\n"
        "    return {\n"
        "        'impacted': [\n"
        "            {'component_id': 'comp-foo', 'reason': 'direct', 'via': None},\n"
        "        ],\n"
        "        'precondition_error': None,\n"
        "    }\n",
    )

    _write(
        gen / "spec-reviewer" / "spec_reviewer.py",
        "class _ReviewReport:\n"
        "    def __init__(self, targets):\n"
        "        self.targets = list(targets)\n"
        "        self.criteria_checked = ['AC-FOO-001']\n"
        "        self.findings = []\n"
        "        self.gaps = []\n"
        "        self.writable = {'AC-FOO-001': None}\n"
        "        self.lint_findings = []\n"
        "        self.proposals = []\n"
        "        self.cached = []\n"
        "        self.degraded = True\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {\n"
        "            'targets': list(self.targets),\n"
        "            'criteria_checked': list(self.criteria_checked),\n"
        "            'findings': list(self.findings),\n"
        "            'gaps': list(self.gaps),\n"
        "            'writable': dict(self.writable),\n"
        "            'lint_findings': list(self.lint_findings),\n"
        "            'proposals': list(self.proposals),\n"
        "            'cached': list(self.cached),\n"
        "            'degraded': self.degraded,\n"
        "        }\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return self.to_dict()[key]\n"
        "\n"
        "\n"
        "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
        "          write_proposals=False, fresh=False):\n"
        "    return _ReviewReport(targets)\n"
        "\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n",
    )

    redundancy_text = json.dumps({"redundancy_flags": []})
    _write(
        gen / "llm-endpoint" / "llm_endpoint.py",
        "import json\n"
        "import os\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "COMPLETENESS = " + repr(completeness_text) + "\n"
        "REDUNDANCY = " + repr(redundancy_text) + "\n"
        "\n"
        "\n"
        "def complete(prompt, model, backend=None, **params):\n"
        "    index = 0\n"
        "    if os.path.exists(LOG):\n"
        "        with open(LOG, 'r', encoding='utf-8') as fh:\n"
        "            index = sum(1 for line in fh if line.strip())\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(prompt) + '\\n')\n"
        "    text = COMPLETENESS if index == 0 else REDUNDANCY\n"
        "    return {\n"
        "        'text': text,\n"
        "        'model': model,\n"
        "        'backend': 'mock',\n"
        "        'model_call_error': None,\n"
        "    }\n",
    )


def test_ac_assist_004_completeness_prompt_and_reply(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "prompts.log"

    _build_corpus(repo_root)
    completeness_text = json.dumps(
        {"completeness_score": 0.5, "completeness_rationale": "R-FOO-002 untested"}
    )
    _write_stand_ins(repo_root, log_path, completeness_text)

    report = spec_completeness_assistant.assist(
        ["comp-foo"], repo_root, model="fake-model"
    )

    assert log_path.is_file(), "llm-endpoint stand-in was never called"
    lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) >= 1
    first_prompt = json.loads(lines[0])

    assert "MUST return 2 * x" in first_prompt
    assert "Then it returns 4" in first_prompt
    assert "No acceptance criterion covers R-FOO-002." in first_prompt

    assert field(report, "completeness_score") == 0.5
    assert field(report, "completeness_rationale") == "R-FOO-002 untested"