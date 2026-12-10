# hotdocs-criterion: sha256:3b482e4177f5fd6e58a5fb278fe7cc53d34da6ce13f7b9f4d4d02857e0fb4521
import os
from pathlib import Path

import spec_completeness_assistant


EXPECTED_FIELDS = [
    "lint_findings",
    "halted",
    "predicted_blast_radius",
    "criterion_reviews",
    "completeness_score",
    "completeness_rationale",
    "redundancy_flags",
    "degraded",
]


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


SPEC_LINTER_SRC = (
    "def lint(paths, repo_root, strict=False, judge=None):\n"
    "    return {'findings': [], 'summary': {'hard_failures': 0, 'warnings': 0, 'skipped': 0}}\n"
)

IMPACT_ANALYZER_SRC = (
    "def compute_blast_radius(changed_ids, repo_root):\n"
    "    return {\n"
    "        'impacted': [\n"
    "            {'component_id': " + repr("comp-foo") + ", 'reason': 'direct', 'via': None},\n"
    "        ],\n"
    "        'precondition_error': None,\n"
    "    }\n"
)

SPEC_REVIEWER_SRC = (
    "class _ReviewReport:\n"
    "    def __init__(self, targets):\n"
    "        self.targets = list(targets)\n"
    "        self.criteria_checked = [" + repr("AC-FOO-001") + "]\n"
    "        self.findings = []\n"
    "        self.gaps = []\n"
    "        self.writable = {" + repr("AC-FOO-001") + ": None}\n"
    "        self.lint_findings = []\n"
    "        self.proposals = []\n"
    "        self.cached = []\n"
    "        self.degraded = True\n"
    "\n"
    "    def __getitem__(self, key):\n"
    "        return getattr(self, key)\n"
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
    "\n"
    "def check(targets, repo_root, model=None, *, llm_backend=None, write_proposals=False):\n"
    "    return _ReviewReport(targets)\n"
    "\n"
    "\n"
    "def glossary_judge(model, llm_backend=None):\n"
    "    def judge(term, local_text, glossary_text):\n"
    "        return None\n"
    "    return judge\n"
)

LLM_ENDPOINT_SRC = (
    "def complete(prompt, model, backend=None, **params):\n"
    "    return {\n"
    "        'text': None,\n"
    "        'model': model,\n"
    "        'backend': 'mock',\n"
    "        'model_call_error': {'category': 'network', 'message': 'stand-in'},\n"
    "    }\n"
)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fixture(repo_root):
    _write(repo_root / "gen" / "spec-linter" / "spec_linter.py", SPEC_LINTER_SRC)
    _write(repo_root / "gen" / "impact-analyzer" / "impact_analyzer.py", IMPACT_ANALYZER_SRC)
    _write(repo_root / "gen" / "spec-reviewer" / "spec_reviewer.py", SPEC_REVIEWER_SRC)
    _write(repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py", LLM_ENDPOINT_SRC)

    comp = repo_root / "specs" / "components" / "foo"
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
        "## Purpose\n"
        "\n"
        "A fixture component.\n",
    )
    _write(
        comp / "requirements" / "R-FOO-001.md",
        "# R-FOO-001\n"
        "\n"
        "**R-FOO-001** \u2014 `foo` MUST return its input unchanged.\n",
    )
    _write(
        comp / "acceptance" / "AC-FOO-001.md",
        "# AC-FOO-001\n"
        "\n"
        "Covers: R-FOO-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n"
        "Given an input x\n"
        "When foo(x) runs\n"
        "Then it returns x\n"
        "```\n",
    )


def _snapshot(repo_root):
    files = {}
    dirs = set()
    for dirpath, dirnames, filenames in os.walk(repo_root):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        rel_dir = Path(dirpath).relative_to(repo_root)
        if "__pycache__" in rel_dir.parts:
            continue
        for d in dirnames:
            dirs.add((rel_dir / d).as_posix())
        for name in filenames:
            p = Path(dirpath) / name
            files[(rel_dir / name).as_posix()] = p.read_bytes()
    return files, dirs


def test_ac_assist_008_to_dict_holds_every_field_and_repo_unchanged(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    _build_fixture(repo_root)

    before_files, before_dirs = _snapshot(repo_root)

    report = spec_completeness_assistant.assist(["R-FOO-001"], repo_root)

    data = report.to_dict()
    assert isinstance(data, dict)
    for name in EXPECTED_FIELDS:
        assert name in data, "to_dict() lacks field " + repr(name)
    assert set(data.keys()) == set(EXPECTED_FIELDS)

    assert "predicted_blast_radius" in data
    assert "completeness_score" in data
    assert "redundancy_flags" in data

    assert data["predicted_blast_radius"] == ["comp-foo"]
    assert data["degraded"] is True
    assert data["halted"] is False
    assert data["lint_findings"] == []
    assert isinstance(data["redundancy_flags"], list)

    assert field(report, "predicted_blast_radius") == ["comp-foo"]
    assert field(report, "degraded") is True

    after_files, after_dirs = _snapshot(repo_root)
    assert sorted(after_files.keys()) == sorted(before_files.keys())
    for rel, content in before_files.items():
        assert after_files[rel] == content, "file changed: " + rel
    assert after_dirs == before_dirs