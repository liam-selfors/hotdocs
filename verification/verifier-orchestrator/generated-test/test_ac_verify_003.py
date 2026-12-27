# hotdocs-criterion: sha256:12a6d277d57c5aacba2f958f77f0445112f978066a28deccbe75a86915345591
import json
import os
import socket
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
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(component_id) + ' ' + str(criterion_id) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-WIDGET-001',\n"
        "        'criterion_text': 'Given the widget spec When a reviewer reads it Then it is clear',\n"
        "        'requirement_text': 'The widget spec MUST be clear.',\n"
        "        'interface': 'make_widget(x)',\n"
        "        'glossary': 'Glossary.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def llm_endpoint_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
        "def complete(*args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete called\\n')\n"
        "    raise RuntimeError('verify must not call a model itself')\n"
    )


def probe_source():
    return (
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n"
    )


def build_fixture(repo_root, logs):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Widget** — a thing under test.\n",
    )
    write(
        repo_root / "specs" / "product" / "widget.md",
        "---\n"
        "id: P-WIDGET\n"
        "title: Widget capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# P-WIDGET\n"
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
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-WIDGET]\n"
        "---\n"
        "\n"
        "# Widget\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Makes widgets.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "interface" / "library.md",
        "# Library\n\n```\nmake_widget(x)\n```\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n\n**R-WIDGET-001** — The widget spec MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the widget spec\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        repo_root / "gen" / "widget" / "widget.py",
        "def make_widget(x):\n    return x\n",
    )
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(logs / "assembler.log"),
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        llm_endpoint_source(logs / "llm.log"),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())


def make_claude_tripwire(bin_dir, log_path):
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = bin_dir / "claude"
    script.write_text(
        "#!/bin/sh\n" + "echo called >> " + repr(str(log_path)) + "\n" + "exit 1\n",
        encoding="utf-8",
    )
    script.chmod(0o755)


def test_llm_judge_criterion_skipped_without_judge(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logs = tmp_path / "logs"
    logs.mkdir()
    build_fixture(repo_root, logs)

    bin_dir = tmp_path / "bin"
    make_claude_tripwire(bin_dir, logs / "claude.log")
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    for name in (
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    connections = []
    real_connect = socket.socket.connect

    def guarded_connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            connections.append(repr(address))
            raise OSError("network access is not allowed in this test")
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)

    report = verifier_orchestrator.verify("comp-widget", repo_root)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-WIDGET-001"]
    assert len(matching) == 1, criteria
    entry = matching[0]
    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "skipped"
    if isinstance(entry, dict):
        assert "rationale" in entry, entry
    assert field(entry, "rationale") is None

    as_dict = report.to_dict()
    json_entries = [c for c in as_dict["criteria"] if c["id"] == "AC-WIDGET-001"]
    assert len(json_entries) == 1
    assert json_entries[0]["result"] == "skipped"
    assert "rationale" in json_entries[0]
    assert json_entries[0]["rationale"] is None
    assert json.loads(json.dumps(as_dict))["criteria"][0]["rationale"] is None

    llm_log = logs / "llm.log"
    assert not llm_log.exists() or llm_log.read_text(encoding="utf-8") == ""
    claude_log = logs / "claude.log"
    assert not claude_log.exists() or claude_log.read_text(encoding="utf-8") == ""
    assert connections == []