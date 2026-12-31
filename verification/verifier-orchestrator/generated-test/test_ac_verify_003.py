# hotdocs-criterion: sha256:8092378dc95bea04f247dcf91af8f327e0998507a40c3ba61d880006693cd9b7
import os
import socket
import stat
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, logs):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\n- **Qux** - a fixture term.\n")
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "A fixture capability.\n",
    )
    comp = repo_root / "specs" / "components" / "qux"
    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component with one judged criterion.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** - The qux documentation MUST read clearly.\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the qux documentation\n"
        "When a reader reads it\n"
        "Then it reads clearly\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "qux_value() -> int\n"
        "```\n",
    )
    write(repo_root / "gen" / "qux" / "qux.py", "def qux_value():\n    return 1\n")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "LOG = " + repr(str(logs["assembler"])) + "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(str(criterion_id) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': 'Given the qux documentation When a reader reads it Then it reads clearly',\n"
        "        'requirement_text': 'The qux documentation MUST read clearly.',\n"
        "        'interface': 'qux_value() -> int',\n"
        "        'glossary': 'Qux - a fixture term.',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(logs["llm"])) + "\n"
        "\n"
        "def complete(*args, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('called\\n')\n"
        "    raise RuntimeError('verify must not call a model itself')\n",
    )

    write(
        repo_root / "gen" / "mutation-scorer" / "mutation_scorer.py",
        "LOG = " + repr(str(logs["mutation"])) + "\n"
        "\n"
        "class MutationResult:\n"
        "    def __init__(self):\n"
        "        self.mutation_score = 1.0\n"
        "        self.mutation_error = None\n"
        "        self.faulty_tests = []\n"
        "        self.faulty_output = dict()\n"
        "        self.mutants = 0\n"
        "        self.killed = 0\n"
        "        self.survivors = []\n"
        "        self.shared_sites_skipped = 0\n"
        "        self.signal_sites_skipped = 0\n"
        "        self.containment = None\n"
        "\n"
        "    def to_dict(self):\n"
        "        return dict(\n"
        "            mutation_score=self.mutation_score,\n"
        "            mutation_error=self.mutation_error,\n"
        "            faulty_tests=list(self.faulty_tests),\n"
        "            faulty_output=dict(self.faulty_output),\n"
        "            mutants=self.mutants,\n"
        "            killed=self.killed,\n"
        "            survivors=list(self.survivors),\n"
        "            shared_sites_skipped=self.shared_sites_skipped,\n"
        "            signal_sites_skipped=self.signal_sites_skipped,\n"
        "            containment=self.containment,\n"
        "        )\n"
        "\n"
        "    def __getitem__(self, key):\n"
        "        return getattr(self, key)\n"
        "\n"
        "    def get(self, key, default=None):\n"
        "        return getattr(self, key, default)\n"
        "\n"
        "def score(component_id, repo_root, tests, environment):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(str(component_id) + '\\n')\n"
        "    return MutationResult()\n",
    )

    bin_dir = repo_root / "fakebin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    claude = bin_dir / "claude"
    claude.write_text(
        "#!/bin/sh\n"
        "echo called >> " + str(logs["claude"]) + "\n"
        "exit 1\n",
        encoding="utf-8",
    )
    claude.chmod(claude.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir


def test_llm_judge_criterion_is_skipped_without_a_judge(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    logs = {
        "assembler": log_dir / "assembler.log",
        "llm": log_dir / "llm.log",
        "mutation": log_dir / "mutation.log",
        "claude": log_dir / "claude.log",
    }
    bin_dir = build_fixture(repo_root, logs)

    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))

    connections = []

    def refuse_connect(self, address, *args, **kwargs):
        connections.append(repr(address))
        raise OSError("network access refused by the test")

    def refuse_connect_ex(self, address, *args, **kwargs):
        connections.append(repr(address))
        return 111

    monkeypatch.setattr(socket.socket, "connect", refuse_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse_connect_ex)

    report = verifier_orchestrator.verify("comp-qux", repo_root)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, criteria
    entry = matching[0]
    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "skipped"
    assert "rationale" in entry
    assert field(entry, "rationale") is None

    as_dict = report.to_dict()
    dict_entries = [c for c in as_dict["criteria"] if c["id"] == "AC-QUX-001"]
    assert len(dict_entries) == 1
    assert dict_entries[0]["result"] == "skipped"
    assert "rationale" in dict_entries[0]
    assert dict_entries[0]["rationale"] is None

    # verify did not call a model itself to produce that result
    assert not logs["llm"].exists() or logs["llm"].read_text(encoding="utf-8") == ""
    assert not logs["claude"].exists() or logs["claude"].read_text(encoding="utf-8") == ""
    assert connections == []