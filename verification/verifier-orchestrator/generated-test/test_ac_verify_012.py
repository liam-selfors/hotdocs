# hotdocs-criterion: sha256:a126d56d1a9a10dd1981db49c0a4af763d73c4d52f8d9e32ce74e959a5434650
"""AC-VERIFY-012: an llm-judge criterion's judge is called exactly once."""

from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source(log_path):
    return (
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(criterion_id + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-WIDGET-001',\n"
        "        'criterion_text': 'Given a widget When it is read Then it is clear',\n"
        "        'requirement_text': 'The widget MUST be clear.',\n"
        "        'interface': '# Library',\n"
        "        'glossary': '# Glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "    }\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def scorer_source():
    return (
        "from dataclasses import dataclass, field, asdict\n"
        "\n"
        "@dataclass\n"
        "class MutationResult:\n"
        "    mutation_score: object = 1.0\n"
        "    mutation_error: object = None\n"
        "    faulty_tests: list = field(default_factory=list)\n"
        "    mutants: int = 0\n"
        "    killed: int = 0\n"
        "    survivors: list = field(default_factory=list)\n"
        "    shared_sites_skipped: int = 0\n"
        "    def to_dict(self):\n"
        "        return asdict(self)\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    return MutationResult()\n"
    )


def build_fixture(repo_root, log_dir):
    comp = repo_root / "specs" / "components" / "widget"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component with one llm-judge criterion.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** — The widget's documentation MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the widget's documentation\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "The widget documents no callable.\n",
    )
    write(
        repo_root / "specs" / "product" / "P-WIDGET.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Widget capability\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n")
    write(repo_root / "gen" / "widget" / "widget.py", "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(log_dir / "assembler.log"),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        scorer_source(),
    )


def test_llm_judge_called_exactly_once(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    build_fixture(repo_root, log_dir)

    judge_log = log_dir / "judge.log"

    def judge(bundle):
        with open(judge_log, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {"result": "pass", "rationale": "clear enough"}

    report = verifier_orchestrator.verify("comp-widget", repo_root, judge=judge)

    calls = judge_log.read_text(encoding="utf-8").splitlines() if judge_log.exists() else []
    assert calls == ["called"], "judge was called " + repr(len(calls)) + " times"

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert "AC-WIDGET-001" in ids