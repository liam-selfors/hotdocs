# hotdocs-criterion: sha256:b90653681e45e72423419bfedb1141550a6b501e316ce306e82afbdd17db699c
import json
from pathlib import Path

import spec_completeness_assistant


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _log_prelude(log_path):
    return (
        "import json\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _log(entry):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(json.dumps(entry) + '\\n')\n"
        "\n"
    )


def _write_stand_ins(repo_root, log_path):
    prelude = _log_prelude(log_path)

    linter_src = (
        prelude
        + "def lint(paths, repo_root, strict=False, judge=None):\n"
        "    _log({'fn': 'lint', 'paths': None if paths is None else [str(p) for p in paths],\n"
        "          'repo_root': str(repo_root)})\n"
        "    return {\n"
        "        'findings': [],\n"
        "        'summary': {'hard_failures': 0, 'warnings': 0, 'skipped': 0},\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "spec-linter" / "spec_linter.py", linter_src)

    impact_src = (
        prelude
        + "def compute_blast_radius(changed_ids, repo_root):\n"
        "    _log({'fn': 'compute_blast_radius', 'changed_ids': list(changed_ids),\n"
        "          'repo_root': str(repo_root)})\n"
        "    return {\n"
        "        'impacted': [\n"
        "            {'component_id': 'comp-alpha', 'reason': 'direct', 'via': None,\n"
        "             'guarantee_ids': None},\n"
        "            {'component_id': 'comp-beta', 'reason': 'transitive-interface',\n"
        "             'via': 'comp-alpha', 'guarantee_ids': None},\n"
        "        ],\n"
        "        'precondition_error': None,\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", impact_src)

    reviewer_src = (
        prelude
        + "class _ReviewReport:\n"
        "    def __init__(self, targets):\n"
        "        self.targets = list(targets)\n"
        "        self.criteria_checked = []\n"
        "        self.findings = []\n"
        "        self.gaps = []\n"
        "        self.writable = {}\n"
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
        "def check(targets, repo_root, model=None, *, llm_backend=None,\n"
        "          write_proposals=False, fresh=False):\n"
        "    _log({'fn': 'check', 'targets': list(targets), 'repo_root': str(repo_root)})\n"
        "    return _ReviewReport(targets)\n"
        "\n"
        "def glossary_judge(model, llm_backend=None):\n"
        "    _log({'fn': 'glossary_judge', 'model': model})\n"
        "    def judge(term, local_text, glossary_text):\n"
        "        return None\n"
        "    return judge\n"
    )
    _write(repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py", reviewer_src)

    endpoint_src = (
        prelude
        + "def complete(prompt, model, *, backend=None, **params):\n"
        "    _log({'fn': 'complete', 'model': model})\n"
        "    return {\n"
        "        'text': None,\n"
        "        'model': model,\n"
        "        'backend': 'mock',\n"
        "        'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
        "    }\n"
    )
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", endpoint_src)


def _read_log(log_path):
    if not log_path.is_file():
        return []
    return [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_ac_assist_002_predicted_blast_radius_is_exactly_alpha_and_beta(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_path = tmp_path / "calls.log"
    _write_stand_ins(repo_root, log_path)

    report = spec_completeness_assistant.assist(["R-ALPHA-001"], repo_root)

    radius = field(report, "predicted_blast_radius")
    assert list(radius) == ["comp-alpha", "comp-beta"]

    calls = _read_log(log_path)
    blast_calls = [c for c in calls if c["fn"] == "compute_blast_radius"]
    assert len(blast_calls) == 1
    assert blast_calls[0]["changed_ids"] == ["R-ALPHA-001"]
    assert blast_calls[0]["repo_root"] == str(repo_root)

    as_dict = report.to_dict()
    assert as_dict["predicted_blast_radius"] == ["comp-alpha", "comp-beta"]