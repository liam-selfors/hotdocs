# hotdocs-criterion: sha256:32e54c56479a0b4acb63e6be4809a1236000f2d3adc1957e82de4101c07997b8
import os
import socket
import stat
from pathlib import Path

import verifier_orchestrator


SLUG = "foo-thing"
COMPONENT_ID = "comp-foo-thing"
MODULE = "foo_thing"
CRITERION_ID = "AC-FOO-001"
REQUIREMENT_ID = "R-FOO-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def read_lines(path):
    if not path.exists():
        return []
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_fixture(repo_root, logs):
    comp_dir = repo_root / "specs" / "components" / SLUG

    write(
        repo_root / "specs" / "product" / "foo.md",
        "---\n"
        "id: P-FOO\n"
        "title: Foo capability\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "---\n"
        "\n"
        "# Foo capability\n"
        "\n"
        "A capability the fixture component realizes.\n",
    )

    write(
        comp_dir / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Foo thing\n"
        "status: draft\n"
        "owners: [test-team]\n"
        "realizes: [P-FOO]\n"
        "---\n"
        "\n"
        "# Foo thing\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component with one llm-judge criterion.\n",
    )

    write(
        comp_dir / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** - The component's documentation MUST be clear.\n",
    )

    write(
        comp_dir / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar(x)\n"
        "```\n",
    )

    write(
        comp_dir / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the component's documentation\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        "```\n",
    )

    # Code under test: one function, no tests import it.
    write(
        repo_root / "gen" / SLUG / (MODULE + ".py"),
        "def bar(x):\n"
        "    return x\n",
    )

    # Fake spec-bundle-assembler: logs each call, returns a full CriterionBundle mapping.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "from pathlib import Path\n"
        "\n"
        "LOG = " + repr(str(logs["assembler"])) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(str(component_id) + ' ' + str(criterion_id) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr(REQUIREMENT_ID) + ",\n"
        "        'criterion_text': 'Given the docs\\nWhen read\\nThen clear',\n"
        "        'requirement_text': 'The documentation MUST be clear.',\n"
        "        'interface': 'bar(x)',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "    }\n",
    )

    # Fake test-probe: always ok, so nothing fails on probing.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )

    # Fake llm-endpoint: records any model call verify might make through it.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(logs["llm"])) + "\n"
        "\n"
        "def complete(*args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('called\\n')\n"
        "    raise RuntimeError('verify must not call a model itself')\n",
    )

    # Fake test-author: records any call.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(logs["author"])) + "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(*args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('called\\n')\n"
        "    raise RuntimeError('verify must not author a test here')\n",
    )

    # Fake `claude` CLI on PATH: records any invocation of a CLI-backed model.
    bin_dir = repo_root / "fakebin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    for prog in ("claude", "ollama"):
        script = bin_dir / prog
        script.write_text(
            "#!/bin/sh\n"
            "echo called >> " + str(logs["cli"]) + "\n"
            "exit 1\n",
            encoding="utf-8",
        )
        script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return bin_dir


def test_llm_judge_criterion_skipped_with_null_rationale_and_no_model_call(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    logs = {
        "assembler": log_dir / "assembler.log",
        "llm": log_dir / "llm.log",
        "author": log_dir / "author.log",
        "cli": log_dir / "cli.log",
    }
    bin_dir = build_fixture(repo_root, logs)

    # No credentials for any hosted model, and a CLI model that only records.
    for var in (
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "OPENAI_BASE_URL",
        "OLLAMA_HOST",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))

    # Record and refuse any in-process network connection (a direct model call).
    network_attempts = []
    real_connect = socket.socket.connect

    def guarded_connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            network_attempts.append(address)
            raise OSError("network disabled in test")
        return real_connect(self, address)

    def guarded_create_connection(address, *args, **kwargs):
        network_attempts.append(address)
        raise OSError("network disabled in test")

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket, "create_connection", guarded_create_connection)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root, judge=None)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    entry = matching[0]

    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "skipped"
    if isinstance(entry, dict):
        assert "rationale" in entry, entry
        assert entry["rationale"] is None
    else:
        assert getattr(entry, "rationale") is None

    # verify did not call a model itself to produce that result.
    assert read_lines(logs["llm"]) == []
    assert read_lines(logs["author"]) == []
    assert read_lines(logs["cli"]) == []
    assert network_attempts == []