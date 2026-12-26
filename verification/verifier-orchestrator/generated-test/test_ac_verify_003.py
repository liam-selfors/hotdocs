# hotdocs-criterion: sha256:daa00e782e607a4227839540ce22edd5a5dab63866e5af1dede5f53d99eaa152
import os
import socket
import stat
import subprocess
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"
REQUIREMENT_ID = "R-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, log_dir):
    comp = repo_root / "specs" / "components" / SLUG

    write(
        comp / "component.md",
        "---\n"
        "id: comp-qux\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "Qux produces clear output.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# P-QUX\n"
        "\n"
        "Qux capability.\n",
    )
    write(
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** — The component's documentation MUST be clear.\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the component's documentation\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "Qux documents no callables.\n",
    )
    write(comp / "constraints.md", "No constraints.\n")
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNothing here.\n")

    # The code under test: an empty module.
    write(repo_root / "gen" / SLUG / "qux.py", "")

    assembler_log = log_dir / "assembler.log"
    bundle = {
        "component_id": COMPONENT_ID,
        "criterion_id": CRITERION_ID,
        "covers": REQUIREMENT_ID,
        "criterion_text": "Given the component's documentation\nWhen a reviewer reads it\nThen it is clear",
        "requirement_text": "**R-QUX-001** — The component's documentation MUST be clear.",
        "interface": "# Library\n\nQux documents no callables.",
        "glossary": "# Glossary\n\nNothing here.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "BUNDLE = " + repr(bundle) + "\n"
        "LOG = " + repr(str(assembler_log)) + "\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write(str(criterion_id) + '\\n')\n"
        "    result = dict(BUNDLE)\n"
        "    result['component_id'] = component_id\n"
        "    result['criterion_id'] = criterion_id\n"
        "    return result\n",
    )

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

    # Stand-in model paths: any call to one is logged.
    model_log = log_dir / "model.log"
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(model_log)) + "\n"
        "\n"
        "def complete(*args, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('llm-endpoint complete\\n')\n"
        "    raise RuntimeError('no model may be called')\n",
    )
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(model_log)) + "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(*args, **kwargs):\n"
        "    with open(LOG, 'a') as f:\n"
        "        f.write('test-author author_test\\n')\n"
        "    raise RuntimeError('no model may be called')\n",
    )

    bin_dir = log_dir / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    for tool in ("claude", "ollama"):
        script = bin_dir / tool
        script.write_text(
            "#!/bin/sh\n"
            "echo " + tool + " >> " + str(model_log) + "\n"
            "exit 1\n",
            encoding="utf-8",
        )
        script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    return model_log, bin_dir


def test_llm_judge_criterion_skipped_without_judge(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    model_log, bin_dir = build_fixture(repo_root, log_dir)

    # Any model reached by its usual means is recorded.
    monkeypatch.setenv("PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", ""))
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)

    connections = []

    def refuse_connect(self, address, *args, **kwargs):
        connections.append(address)
        raise OSError("network disabled by test")

    def refuse_connect_ex(self, address, *args, **kwargs):
        connections.append(address)
        return 111

    def refuse_create_connection(address, *args, **kwargs):
        connections.append(address)
        raise OSError("network disabled by test")

    monkeypatch.setattr(socket.socket, "connect", refuse_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse_connect_ex)
    monkeypatch.setattr(socket, "create_connection", refuse_create_connection)

    started = []
    real_popen = subprocess.Popen

    class RecordingPopen(real_popen):
        def __init__(self, args, *a, **kw):
            started.append(args)
            super().__init__(args, *a, **kw)

    monkeypatch.setattr(subprocess, "Popen", RecordingPopen)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    entry = matching[0]

    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "skipped"
    if isinstance(entry, dict):
        assert "rationale" in entry, entry
    assert field(entry, "rationale") is None

    # verify called no model itself to produce the result.
    assert not model_log.exists(), model_log.read_text(encoding="utf-8")
    assert connections == []
    for args in started:
        argv = [args] if isinstance(args, (str, bytes, os.PathLike)) else list(args)
        if not argv:
            continue
        first = os.path.basename(str(argv[0]))
        assert first not in ("claude", "ollama"), args