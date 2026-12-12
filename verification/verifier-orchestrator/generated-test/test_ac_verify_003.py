# hotdocs-criterion: sha256:26cf99132947aa1f192caac5ac745ccc25ab53b6b1df252b5928128bd62fe28e
import shutil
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
        "        fh.write(str(criterion_id) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-WIDGET-001',\n"
        "        'criterion_text': 'Given the widget docs When read Then clear',\n"
        "        'requirement_text': 'The widget docs MUST be clear.',\n"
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


def llm_endpoint_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def complete(*args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('called\\n')\n"
        "    raise RuntimeError('no model may be called in this test')\n"
    )


def build_fixture(repo_root, logs):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Widget** — a thing.\n")
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [tester]\n"
        "---\n"
        "\n"
        "# Widget capability\n"
        "\n"
        "Widgets exist.\n",
    )
    comp = repo_root / "specs" / "components" / "widget"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-widget\n"
        "title: Widget\n"
        "status: draft\n"
        "owners: [tester]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A widget component.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n**R-WIDGET-001** — The widget documentation MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the widget documentation\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(comp / "interface" / "library.md", "# Library\n\n```\nwidget_size()\n```\n")
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(repo_root / "gen" / "widget" / "widget.py", "")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(logs["assembler"]),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        llm_endpoint_source(logs["llm"]),
    )

    live = (
        Path(verifier_orchestrator.__file__).resolve().parents[1] / "spec-bundle-assembler"
    ).resolve().parents[1]
    compiler_src = live / "pipeline" / "criterion-compiler"
    if compiler_src.is_dir():
        shutil.copytree(
            compiler_src,
            repo_root / "pipeline" / "criterion-compiler",
            ignore=shutil.ignore_patterns("__pycache__"),
        )


def test_llm_judge_criterion_skipped_without_judge(tmp_path, monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)

    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = {
        "assembler": tmp_path / "assembler.log",
        "llm": tmp_path / "llm.log",
    }
    build_fixture(repo_root, logs)

    report = verifier_orchestrator.verify("comp-widget", repo_root, judge=None, test_author=None)

    criteria = field(report, "criteria")
    entries = [c for c in criteria if field(c, "id") == "AC-WIDGET-001"]
    assert len(entries) == 1, criteria
    entry = entries[0]

    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "skipped"
    if isinstance(entry, dict):
        assert "rationale" in entry
    assert field(entry, "rationale") is None

    # verify did not call a model itself to produce that result
    assert not logs["llm"].exists() or logs["llm"].read_text(encoding="utf-8") == ""