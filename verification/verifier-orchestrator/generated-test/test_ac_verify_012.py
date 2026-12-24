# hotdocs-criterion: sha256:86d4f98c2eec70a5c00758a594064bbe247c9a69f1379d843f4c0c02a7c6b286
import json
from pathlib import Path

import verifier_orchestrator


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEXT = (
    "Given the widget spec\n"
    "When a reviewer reads it\n"
    "Then it is clear\n"
)


def build_fixture(repo_root):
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
        "A fixture component.\n",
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
        "A fixture capability.\n",
    )
    write(
        comp / "requirements" / "R-WIDGET-001.md",
        "# R-WIDGET-001\n"
        "\n"
        "**R-WIDGET-001** — The widget spec MUST be clear.\n",
    )
    write(
        comp / "acceptance" / "AC-WIDGET-001.md",
        "# AC-WIDGET-001\n"
        "\n"
        "Covers: R-WIDGET-001\n"
        "Kind: llm-judge\n"
        "\n"
        "```gherkin\n"
        + CRITERION_TEXT
        + "```\n",
    )
    write(
        comp / "interface" / "library.md",
        "# Library\n"
        "\n"
        "This fixture documents no callables.\n",
    )
    write(comp / "constraints.md", "No constraints.\n")
    write(repo_root / "gen" / "widget" / "widget.py", "")

    bundle = {
        "component_id": "comp-widget",
        "criterion_id": "AC-WIDGET-001",
        "covers": "R-WIDGET-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": "**R-WIDGET-001** — The widget spec MUST be clear.",
        "interface": "# Library\n\nThis fixture documents no callables.",
        "glossary": "",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {},
    }
    write(
        repo_root / "gen" / "spec-bundle-assembler" / "spec_bundle_assembler.py",
        "import json\n"
        "\n"
        "class PreconditionFailure(Exception):\n"
        "    pass\n"
        "\n"
        "_BUNDLE = json.loads(" + repr(json.dumps(bundle)) + ")\n"
        "\n"
        "def assemble(component_id, repo_root, mode='cold'):\n"
        "    raise PreconditionFailure('not used in this fixture')\n"
        "\n"
        "def assemble_criterion(component_id, criterion_id, repo_root):\n"
        "    result = dict(_BUNDLE)\n"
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
        "\n"
        "    def to_dict(self):\n"
        "        return {'ok': self.ok, 'findings': list(self.findings)}\n"
        "\n"
        "def probe(test_source, criterion_bundle, module_name, **kwargs):\n"
        "    return _Report()\n",
    )


def make_counting_judge(log_path):
    def judge(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {"result": "pass", "rationale": "The spec is clear."}

    return judge


def test_llm_judge_called_exactly_once(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)

    log_path = tmp_path / "judge_calls.log"
    judge = make_counting_judge(log_path)

    report = verifier_orchestrator.verify("comp-widget", repo_root, judge=judge)

    criteria = field(report, "criteria")
    ids = [field(c, "id") for c in criteria]
    assert "AC-WIDGET-001" in ids

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert len(calls) == 1, "judge was called " + str(len(calls)) + " times, expected exactly 1"