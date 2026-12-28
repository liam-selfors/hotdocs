# hotdocs-criterion: sha256:f0bef5feb579b21620c35c996bdf8a3d0e49ce1cdf3af3dad8e74d683cb4af10
import os
import socket
from pathlib import Path

import verifier_orchestrator


SLUG = "judgeonly"
COMPONENT_ID = "comp-" + SLUG
CRITERION_ID = "AC-JUDGEONLY-001"
REQUIREMENT_ID = "R-JUDGEONLY-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root, logs):
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Judge Only\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "depends_on: []\n"
        "realizes: [P-JUDGEONLY]\n"
        "---\n"
        "\n"
        "# Judge Only\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component with one llm-judge criterion.\n",
    )
    write(
        repo_root / "specs" / "product" / "judgeonly.md",
        "---\n"
        "id: P-JUDGEONLY\n"
        "title: Judge Only Capability\n"
        "status: draft\n"
        "owners: [pipeline-team]\n"
        "---\n"
        "\n"
        "# Judge Only Capability\n"
        "\n"
        "A fixture capability.\n",
    )
    write(
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** — The interface text MUST be clear.\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the component's interface text\n"
        "When a reviewer reads it\n"
        "Then it is clear and free of contradiction\n"
        "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "bar(x) -> int\n"
        "```\n",
    )
    write(comp / "constraints.md", "No constraints.\n")
    write(
        repo_root / "gen" / SLUG / (SLUG + ".py"),
        "def bar(x):\n"
        "    return x\n",
    )

    # Fake spec-bundle-assembler.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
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
        "        'criterion_text': 'Given x When y Then z',\n"
        "        'requirement_text': 'The interface text MUST be clear.',\n"
        "        'interface': 'bar(x) -> int',\n"
        "        'glossary': '',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    raise PreconditionFailure('not used')\n",
    )

    # Fake test-probe, accepting everything.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        "class _Report:\n"
        "    def __init__(self):\n"
        "        self.ok = True\n"
        "        self.findings = []\n"
        "    def to_dict(self):\n"
        "        return {'ok': True, 'findings': []}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )

    # Fake model endpoint: records any call, so a model call by verify is visible.
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        "LOG = " + repr(str(logs["model"])) + "\n"
        "\n"
        "def complete(*args, **kwargs):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('complete\\n')\n"
        "    raise RuntimeError('verify must not call a model itself')\n",
    )

    # Fake test-author: records any call.
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        "LOG = " + repr(str(logs["model"])) + "\n"
        "GATE_VERSION = 'generated_test@3.0.0'\n"
        "\n"
        "def author_test(bundle, model, seed=0, *, repo_root=None, llm_backend=None):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('author_test\\n')\n"
        "    raise RuntimeError('verify must not call a model itself')\n",
    )


def test_llm_judge_criterion_skipped_without_judge(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    logdir = tmp_path / "logs"
    logdir.mkdir()
    logs = {
        "assembler": logdir / "assembler.log",
        "model": logdir / "model.log",
    }
    build_fixture(repo_root, logs)

    # No credentials for any model provider are available.
    for name in (
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    # Record any in-process network connection attempt (a model call would need one).
    attempts = []
    real_connect = socket.socket.connect

    def guarded_connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            attempts.append(address)
            raise OSError("network disabled by test")
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.chdir(repo_root)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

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

    # The JSON form agrees.
    as_dict = report.to_dict()
    json_entries = [c for c in as_dict["criteria"] if c["id"] == CRITERION_ID]
    assert len(json_entries) == 1
    assert json_entries[0]["result"] == "skipped"
    assert "rationale" in json_entries[0]
    assert json_entries[0]["rationale"] is None

    # verify did not call a model itself to produce that result.
    model_calls = (
        logs["model"].read_text(encoding="utf-8").splitlines()
        if logs["model"].exists()
        else []
    )
    assert model_calls == []
    assert attempts == []