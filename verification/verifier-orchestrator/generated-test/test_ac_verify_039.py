# hotdocs-criterion: sha256:52345315913ade5c4d23a35704b67d8ef8c54dcd8f9947f70ece87c2128085ae
import json
from pathlib import Path

import verifier_orchestrator


FIXTURE_REL = "specs/components/qux/acceptance/fixtures/broken.py"
EXPECTED_MESSAGE = (
    "fixture specs/components/qux/acceptance/fixtures/broken.py "
    "failed to import: RuntimeError: boom"
)


def field(value, name):
    return value[name] if isinstance(value, dict) else getattr(value, name)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CRITERION_TEXT = (
    "Given a qux value of 1\n"
    "When baz is called with it\n"
    "Then it returns 1\n"
)

REQUIREMENT_TEXT = "**R-QUX-001** \u2014 `baz(x)` MUST return `x`."

INTERFACE_TEXT = "# Library\n\n```\nbaz(x)\n```\n"


def build_fixture(repo_root):
    write(repo_root / "specs" / "glossary.md", "# Glossary\n\nNo terms.\n")
    write(
        repo_root / "specs" / "product" / "qux.md",
        "---\n"
        "id: P-QUX\n"
        "title: Qux capability\n"
        "status: draft\n"
        "owners: [qux-team]\n"
        "---\n"
        "\n"
        "# Qux capability\n"
        "\n"
        "Qux returns what it is given.\n",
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
        "Returns what it is given.\n",
    )
    write(
        comp / "requirements" / "R-QUX-001.md",
        "# R-QUX-001\n\n" + REQUIREMENT_TEXT + "\n",
    )
    write(comp / "interface" / "library.md", INTERFACE_TEXT)
    write(comp / "constraints.md", "None.\n")
    write(
        comp / "acceptance" / "AC-QUX-001.md",
        "# AC-QUX-001\n"
        "\n"
        "Covers: R-QUX-001\n"
        "Kind: generated-test\n"
        "\n"
        "```gherkin\n" + CRITERION_TEXT + "```\n",
    )
    write(repo_root / FIXTURE_REL, "raise RuntimeError('boom')\n")
    write(repo_root / "gen" / "qux" / "qux.py", "def baz(x):\n    return x\n")

    bundle = {
        "component_id": "comp-qux",
        "criterion_id": "AC-QUX-001",
        "covers": "R-QUX-001",
        "criterion_text": CRITERION_TEXT,
        "requirement_text": REQUIREMENT_TEXT,
        "interface": INTERFACE_TEXT,
        "glossary": "No terms.",
        "dependency_interfaces": {},
        "testing": "",
        "fixtures": {"broken": "raise RuntimeError('boom')\n"},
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


def make_test_author(log_path):
    def test_author_stand_in(bundle):
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write("called\n")
        return {
            "model": "stand-in",
            "seed": 0,
            "prompt_version": "v1",
            "cache_hit": False,
            "model_call_error": None,
            "file": {
                "path": "verification/qux/generated-test/test_ac_qux_001.py",
                "content": "def test_ok():\n    assert True\n",
            },
        }

    return test_author_stand_in


def test_broken_fixture_fails_environment(tmp_path):
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    build_fixture(repo_root)
    log_path = tmp_path / "test_author.log"

    report = verifier_orchestrator.verify(
        "comp-qux", repo_root, test_author=make_test_author(log_path)
    )

    criteria = field(report, "criteria")
    matching = [c for c in criteria if field(c, "id") == "AC-QUX-001"]
    assert len(matching) == 1, criteria
    entry = matching[0]
    assert field(entry, "result") == "fail"
    assert field(entry, "failure_origin") == "environment"
    detail = field(entry, "failure_detail")
    assert field(detail, "message") == EXPECTED_MESSAGE

    calls = log_path.read_text(encoding="utf-8").splitlines() if log_path.exists() else []
    assert calls == []

    assert field(report, "mutation_score") is None