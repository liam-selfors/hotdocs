# hotdocs-criterion: sha256:9c22c04ea7defe73db6706518891abe579a0e3969864224a0efd68fc11ab2f29
import socket
from pathlib import Path

import verifier_orchestrator


COMPONENT_ID = "comp-qux"
SLUG = "qux"
CRITERION_ID = "AC-QUX-001"
REQUIREMENT_ID = "R-QUX-001"


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def has_field(value, name):
    if isinstance(value, dict):
        return name in value
    return hasattr(value, name)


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
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('assemble_criterion ' + str(component_id) + ' ' + str(criterion_id) + '\\n')\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': " + repr(REQUIREMENT_ID) + ",\n"
        "        'criterion_text': 'Given a qux module\\nWhen it is read\\nThen it is clear',\n"
        "        'requirement_text': 'The qux module MUST be clear.',\n"
        "        'interface': '# Library',\n"
        "        'glossary': '# Glossary',\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': '',\n"
        "        'fixtures': {},\n"
        "    }\n"
    )


def probe_source(log_path):
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "\n"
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
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write('probe\\n')\n"
        "    return _Report()\n"
    )


def tripwire_source(log_path, label):
    # A tripwire module: any import or call of it is recorded, so the test
    # can show verify never reached for a model on its own.
    return (
        "LOG = " + repr(str(log_path)) + "\n"
        "\n"
        "with open(LOG, 'a', encoding='utf-8') as _fh:\n"
        "    _fh.write(" + repr(label + " imported\n") + ")\n"
        "\n"
        "\n"
        "def _record(name):\n"
        "    with open(LOG, 'a', encoding='utf-8') as fh:\n"
        "        fh.write(" + repr(label + " ") + " + name + '\\n')\n"
        "\n"
        "\n"
        "def complete(*args, **kwargs):\n"
        "    _record('complete')\n"
        "    raise RuntimeError('model call made by verify')\n"
        "\n"
        "\n"
        "def author_test(*args, **kwargs):\n"
        "    _record('author_test')\n"
        "    raise RuntimeError('model call made by verify')\n"
    )


def build_fixture(repo_root, logs):
    write(
        repo_root / "specs" / "glossary.md",
        "# Glossary\n\n- **Qux** — a fixture component.\n",
    )
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux Capability\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "---\n"
        "\n"
        "# Qux Capability\n"
        "\n"
        "A fixture capability realized by comp-qux.\n",
    )
    comp = repo_root / "specs" / "components" / SLUG
    write(
        comp / "component.md",
        "---\n"
        "id: " + COMPONENT_ID + "\n"
        "title: Qux\n"
        "status: draft\n"
        "owners: [fixture-team]\n"
        "depends_on: []\n"
        "realizes: [P-QUX]\n"
        "---\n"
        "\n"
        "# Qux\n"
        "\n"
        "## Purpose\n"
        "\n"
        "A fixture component whose only criterion is judged.\n",
    )
    write(comp / "constraints.md", "# Constraints\n\nNone.\n")
    write(
        comp / "requirements" / (REQUIREMENT_ID + ".md"),
        "# " + REQUIREMENT_ID + "\n"
        "\n"
        "**" + REQUIREMENT_ID + "** — The qux module MUST be clear.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "The module `qux` defines no public callables.\n",
    )
    write(
        comp / "acceptance" / (CRITERION_ID + ".md"),
        "# " + CRITERION_ID + "\n"
        "\n"
        "Covers: " + REQUIREMENT_ID + "\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the qux module\n"
        "When a reviewer reads it\n"
        "Then it is clear\n"
        "```\n",
    )
    write(repo_root / "gen" / SLUG / "qux.py", "")

    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        assembler_source(logs["assembler"]),
    )
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
        probe_source(logs["probe"]),
    )
    write(
        repo_root / "gen" / "llm-endpoint" / "llm_endpoint.py",
        tripwire_source(logs["model"], "llm_endpoint"),
    )
    write(
        repo_root / "gen" / "test-author" / "test_author.py",
        tripwire_source(logs["model"], "test_author"),
    )


def read_log(path):
    if not Path(path).exists():
        return []
    return [line for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def test_llm_judge_criterion_skipped_with_null_rationale_without_judge(tmp_path, monkeypatch):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    logs = {
        "assembler": log_dir / "assembler.log",
        "probe": log_dir / "probe.log",
        "model": log_dir / "model.log",
    }
    build_fixture(repo_root, logs)

    # No model credentials are available, so a model call could only be
    # attempted, never silently succeed.
    for name in (
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "VAR_ANTHROPIC_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    # Record any outbound network connection made in-process by verify.
    network_attempts = []
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def guarded_connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            network_attempts.append(address)
            raise OSError("network disabled during verify test")
        return real_connect(self, address)

    def guarded_connect_ex(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            network_attempts.append(address)
            return 111
        return real_connect_ex(self, address)

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)

    report = verifier_orchestrator.verify(COMPONENT_ID, repo_root)

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == CRITERION_ID]
    assert len(matching) == 1, criteria
    entry = matching[0]

    assert field(entry, "kind") == "llm-judge"
    assert field(entry, "result") == "skipped"
    assert has_field(entry, "rationale"), entry
    assert field(entry, "rationale") is None

    # verify did not call a model itself to produce that result.
    assert read_log(logs["model"]) == []
    assert network_attempts == []