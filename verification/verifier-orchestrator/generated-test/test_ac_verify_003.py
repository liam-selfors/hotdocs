# hotdocs-criterion: sha256:d2dfbcd6657291671becb7d42538f3875a443d64f21a624474e10b5dbc03d238
import json
import os
import socket
from pathlib import Path

import verifier_orchestrator


SLUG = "judgefix"
COMPONENT_ID = "comp-judgefix"
CRITERION_ID = "AC-JUDGEFIX-001"
REQUIREMENT_ID = "R-JUDGEFIX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assembler_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(str(criterion_id) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr(REQUIREMENT_ID) + ",\n"
        "        'criterion_text': " + repr("Given the component spec\nWhen a reviewer reads it\nThen it is clear") + ",\n"
        "        'requirement_text': " + repr("The component MUST be described clearly.") + ",\n"
        "        'interface': " + repr("# Library\n\nbar_baz(x) -> int") + ",\n"
        "        'glossary': '',\n"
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


def model_sentinel_source(log_path, name):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "def _record(what):\n"
        "    with open(LOG, 'a', encoding='utf-8') as f:\n"
        "        f.write(what + '\\n')\n"
        "\n"
        "def " + name + "(*args, **kwargs):\n"
        "    _record(" + repr(name) + ")\n"
        "    raise RuntimeError('model must not be called')\n"
    )


def build_fixture(repo_root, logs):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Judge Fixture\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "depends_on: []\n"
        "realizes: [P-JUDGEFIX]\n"
        "---\n"
        "\n"
        "# Judge Fixture\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component with one llm-judge criterion.\n",
    )
    write(
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** — The component MUST be described clearly.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar_baz(x) -> int\n"
        "```\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the component spec\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        repo_root / "specs" / "product" / "judgefix.md",
        "---\n"
        "id: P-JUDGEFIX\n"
        "title: Judge Fixture Capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Judge Fixture Capability\n"
        "\n"
        "A capability the fixture component realizes.\n",
    )
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Thing** — a thing.\n")

    write(repo_root / "gen" / SLUG / (SLUG + ".py"), "")
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(logs["assembler"]),
    )
    write(repo_root / "gen" / "test-probe" / "test_probe.py", probe_source())
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        model_sentinel_source(logs["model"], "complete"),
    )
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        model_sentinel_source(logs["model"], "author_test"),
    )


def read_lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_llm_judge_criterion_skipped_without_judge(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    logs = {"assembler": log_dir / "assembler.log", "model": log_dir / "model.log"}
    build_fixture(repo_root, logs)

    for name in (
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "OLLAMA_HOST",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(repo_root)

    network_attempts = []

    def blocked_connect(self, address, *args, **kwargs):
        network_attempts.append(repr(address))
        raise OSError("network blocked by test")

    def blocked_create_connection(address, *args, **kwargs):
        network_attempts.append(repr(address))
        raise OSError("network blocked by test")

    monkeypatch.setattr(socket.socket, "connect", blocked_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked_connect)
    monkeypatch.setattr(socket, "create_connection", blocked_create_connection)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    entry = matching[0]

    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "skipped"
    if isinstance(entry, dict):
        assert "rationale" in entry
    assert field(entry, "rationale") is None

    as_dict = report.to_dict() if hasattr(report, "to_dict") else report
    json.dumps(as_dict)
    dict_entries = [c for c in as_dict["criteria"] if c["id"] == CRITERION_ID]
    assert len(dict_entries) == 1
    assert dict_entries[0]["result"] == "skipped"
    assert "rationale" in dict_entries[0]
    assert dict_entries[0]["rationale"] is None

    # verify did not call a model itself to produce the result
    assert read_lines(logs["model"]) == []
    assert network_attempts == []