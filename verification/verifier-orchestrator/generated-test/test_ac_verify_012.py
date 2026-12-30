# hotdocs-criterion: sha256:562352c9059d7e5a2539676df6bddcdad3d7c93825d935a392aa7d93bd0d03ab
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build_fixture(repo_root):
    # Product capability the unsealed fixture component realizes.
    write(
        repo_root / "specs" / "product" / "qux-capability.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux does a thing.\n",
    )

    comp = repo_root / "specs" / "components" / "qux"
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
        "Qux exists for a verifier test.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n"
        "\n"
        "**R-QUX-001** — The qux documentation MUST be clear.\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "```\n"
        "qux_run(x)\n"
        "```\n",
    )
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        "Given the qux interface documentation\n"
        "When a reader reads it\n"
        "Then it is clear\n"
        "```\n",
    )

    # The component's own code.
    write(
        repo_root / "gen" / "qux" / "qux.py",
        "def qux_run(x):\n"
        "    return x\n",
    )

    # spec-bundle-assembler stand-in: assemble_criterion returns a full
    # CriterionBundle-shaped mapping.
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    return {\n"
        "        'component_id': component_id,\n"
        "        'criterion_id': criterion_id,\n"
        "        'covers': 'R-QUX-001',\n"
        "        'criterion_text': " + repr("Given the qux interface documentation\nWhen a reader reads it\nThen it is clear") + ",\n"
        "        'requirement_text': " + repr("The qux documentation MUST be clear.") + ",\n"
        "        'interface': " + repr("qux_run(x)") + ",\n"
        "        'glossary': " + repr("") + ",\n"
        "        'dependency_interfaces': {},\n"
        "        'testing': " + repr("") + ",\n"
        "        'fixtures': {},\n"
        "    }\n",
    )

    # test-probe stand-in: always ok, no findings.
    write(
        repo_root / "gen" / "test-probe" / "test_probe.py",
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
        "    return _Report()\n",
    )


def make_judge(log_path):
    def judge(bundle):
        try:
            criterion_id = bundle["criterion_id"]
        except Exception:
            criterion_id = getattr(bundle, "criterion_id", None)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"criterion_id": criterion_id}) + "\n")
        return {"result": "pass", "rationale": "clear enough"}

    return judge


def test_llm_judge_called_exactly_once(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    log_path = tmp_path / "judge_calls.log"
    judge = make_judge(log_path)

    report = verifier_orchestrator.verify("comp-qux", repo_root, judge=judge)

    lines = []
    if log_path.exists():
        lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 1, "judge called " + str(len(lines)) + " times: " + repr(lines)
    assert json.loads(lines[0])["criterion_id"] == "AC-QUX-001"

    criteria = field(report, "criteria")
    judged = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(judged) == 1
    assert field(judged[0], "kind") == "llm-judge"